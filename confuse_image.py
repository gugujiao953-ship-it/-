#!/usr/bin/env python3
"""
Reversible image obfuscation tool.

Features:
- Encode: original image -> obfuscated image
- Decode: obfuscated image -> original image
- Same algorithm, fully reversible with the same key and parameters

Usage examples:
  python confuse_image.py encode -i input.png -o hidden.png -k "my-secret"
  python confuse_image.py decode -i hidden.png -o restored.png -k "my-secret"
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import sys
from pathlib import Path
from typing import List, Tuple

import numpy as np
from PIL import Image
from PIL.PngImagePlugin import PngInfo


STEG_MAGIC = b"WBST1"
WB_PAYLOAD_TAG = "wb_payload_v1"


def _keystream_bytes(length: int, key: str) -> bytes:
    if length <= 0:
        return b""
    if not key:
        return bytes(length)
    seed = hashlib.sha256(key.encode("utf-8")).digest()
    stream = bytearray()
    counter = 0
    while len(stream) < length:
        block = hashlib.sha256(seed + counter.to_bytes(8, "big", signed=False)).digest()
        stream.extend(block)
        counter += 1
    return bytes(stream[:length])


def _xor_bytes(data: bytes, key: str) -> bytes:
    ks = _keystream_bytes(len(data), key)
    return bytes(a ^ b for a, b in zip(data, ks))


def _encode_image_b64(image_path: str) -> str:
    image = Image.open(image_path)
    bio = io.BytesIO()
    image.save(bio, format="PNG")
    return base64.b64encode(bio.getvalue()).decode("ascii")


def _decode_image_b64_to_file(encoded: str, output_path: str) -> None:
    raw = base64.b64decode(encoded.encode("ascii"))
    Path(output_path).write_bytes(raw)


def _save_png_with_payload(image: Image.Image, output_path: str, payload: dict | None) -> None:
    if payload is None:
        image.save(output_path)
        return

    info = PngInfo()
    info.add_text(WB_PAYLOAD_TAG, json.dumps(payload, ensure_ascii=False), zip=True)
    image.save(output_path, pnginfo=info)


def _read_payload_from_png(input_path: str) -> dict:
    image = Image.open(input_path)
    raw = image.info.get(WB_PAYLOAD_TAG)
    if not raw:
        raise ValueError("当前图片没有可还原数据。请使用本工具新版生成可还原图。")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("还原数据格式错误。")
    return data


def _derive_seed(key: str, width: int, height: int, mode: str, block_size: int, rounds: int) -> int:
    payload = f"{key}|{width}|{height}|{mode}|{block_size}|{rounds}|wb-confuse-v1"
    digest = hashlib.sha256(payload.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big", signed=False)


def _split_blocks(arr: np.ndarray, block_size: int) -> Tuple[np.ndarray, int, int]:
    """
    Return block view and full block grid sizes.

    blocks shape:
      - grayscale: (rows, cols, bs, bs)
      - color:     (rows, cols, bs, bs, ch)
    """
    h, w = arr.shape[:2]
    rows = h // block_size
    cols = w // block_size
    h_full = rows * block_size
    w_full = cols * block_size

    core = arr[:h_full, :w_full]

    if arr.ndim == 2:
        blocks = core.reshape(rows, block_size, cols, block_size).transpose(0, 2, 1, 3)
    else:
        ch = arr.shape[2]
        blocks = core.reshape(rows, block_size, cols, block_size, ch).transpose(0, 2, 1, 3, 4)
    return blocks, rows, cols


def _merge_blocks(blocks: np.ndarray, target: np.ndarray, block_size: int) -> None:
    rows, cols = blocks.shape[:2]
    h_full = rows * block_size
    w_full = cols * block_size

    if target.ndim == 2:
        restored = blocks.transpose(0, 2, 1, 3).reshape(h_full, w_full)
    else:
        ch = target.shape[2]
        restored = blocks.transpose(0, 2, 1, 3, 4).reshape(h_full, w_full, ch)

    target[:h_full, :w_full] = restored


def _gen_round_data(
    rng: np.random.Generator,
    rows: int,
    cols: int,
    block_shape_tail: Tuple[int, ...],
    rounds: int,
) -> List[Tuple[np.ndarray, np.ndarray]]:
    """
    For each round generate:
    - perm: block permutation of length rows*cols
    - xor_mask: uint8 mask with shape (rows, cols, *block_shape_tail)
    """
    total_blocks = rows * cols
    round_data: List[Tuple[np.ndarray, np.ndarray]] = []
    for _ in range(rounds):
        perm = rng.permutation(total_blocks)
        mask_shape = (rows, cols) + block_shape_tail
        xor_mask = rng.integers(0, 256, size=mask_shape, dtype=np.uint8)
        round_data.append((perm, xor_mask))
    return round_data


def _apply_encode(arr: np.ndarray, key: str, block_size: int, rounds: int, mode: str) -> np.ndarray:
    out = arr.copy()
    blocks, rows, cols = _split_blocks(out, block_size)

    if rows == 0 or cols == 0:
        # Image too small; only xor whole image for reversibility.
        seed = _derive_seed(key, out.shape[1], out.shape[0], mode, block_size, rounds)
        rng = np.random.default_rng(seed)
        mask = rng.integers(0, 256, size=out.shape, dtype=np.uint8)
        return np.bitwise_xor(out, mask)

    seed = _derive_seed(key, out.shape[1], out.shape[0], mode, block_size, rounds)
    rng = np.random.default_rng(seed)

    tail = blocks.shape[2:]
    rounds_data = _gen_round_data(rng, rows, cols, tail, rounds)

    for perm, xor_mask in rounds_data:
        blocks ^= xor_mask
        shuffled = blocks.reshape(rows * cols, *tail).copy()[perm].reshape(blocks.shape)
        blocks[...] = shuffled

    return out


def _apply_decode(arr: np.ndarray, key: str, block_size: int, rounds: int, mode: str) -> np.ndarray:
    out = arr.copy()
    blocks, rows, cols = _split_blocks(out, block_size)

    if rows == 0 or cols == 0:
        seed = _derive_seed(key, out.shape[1], out.shape[0], mode, block_size, rounds)
        rng = np.random.default_rng(seed)
        mask = rng.integers(0, 256, size=out.shape, dtype=np.uint8)
        return np.bitwise_xor(out, mask)

    seed = _derive_seed(key, out.shape[1], out.shape[0], mode, block_size, rounds)
    rng = np.random.default_rng(seed)

    tail = blocks.shape[2:]
    rounds_data = _gen_round_data(rng, rows, cols, tail, rounds)

    for perm, xor_mask in reversed(rounds_data):
        inverse = np.empty_like(perm)
        inverse[perm] = np.arange(perm.size)
        restored = blocks.reshape(rows * cols, *tail).copy()[inverse].reshape(blocks.shape)
        blocks[...] = restored
        blocks ^= xor_mask

    return out


def process_image(
    action: str,
    input_path: str,
    output_path: str,
    key: str,
    block_size: int,
    rounds: int,
) -> None:
    img = Image.open(input_path)

    # Use raw pixel buffer for deterministic round-trip.
    arr = np.array(img)
    mode = img.mode

    if arr.dtype != np.uint8:
        raise ValueError(f"Only 8-bit images are supported, got dtype={arr.dtype}.")

    if action == "encode":
        result = _apply_encode(arr, key, block_size, rounds, mode)
    elif action == "decode":
        result = _apply_decode(arr, key, block_size, rounds, mode)
    else:
        raise ValueError(f"Unknown action: {action}")

    out_img = Image.fromarray(result, mode=mode)

    save_kwargs = {}
    if "icc_profile" in img.info:
        save_kwargs["icc_profile"] = img.info.get("icc_profile")

    # PNG keeps data lossless so decode can recover exact pixels.
    out_img.save(output_path, **save_kwargs)


def create_phantom_image(white_path: str, black_path: str, output_path: str) -> None:
    """
    Create a phantom-tank PNG.

    The result is a transparent grayscale image. On a white background it
    resembles the white image; on a black background it resembles the black
    image. The black image is resized to match the white image.
    """
    white_img = Image.open(white_path).convert("L")
    black_img = Image.open(black_path).convert("L").resize(white_img.size, Image.Resampling.LANCZOS)

    white = np.array(white_img, dtype=np.float32)
    black = np.array(black_img, dtype=np.float32)

    # The compositing equations require white-background brightness >= black.
    white = np.maximum(white, black)
    alpha = 255.0 - (white - black)
    color = np.zeros_like(alpha)

    visible = alpha > 0
    color[visible] = black[visible] * 255.0 / alpha[visible]

    color = np.clip(color, 0, 255).astype(np.uint8)
    alpha = np.clip(alpha, 0, 255).astype(np.uint8)
    rgba = np.dstack([color, color, color, alpha])

    payload = {
        "kind": "phantom",
        "white_png_b64": _encode_image_b64(white_path),
        "black_png_b64": _encode_image_b64(black_path),
    }
    _save_png_with_payload(Image.fromarray(rgba, mode="RGBA"), output_path, payload)


def create_prism_tank_image(visible_path: str, hidden_path: str, output_path: str) -> None:
    """
    Create a prism-tank RGB image.

    - Normal viewing keeps the visible image structure.
    - Through a red filter, hidden content is emphasized.
    """
    visible_img = Image.open(visible_path).convert("RGB")
    hidden_img = Image.open(hidden_path).convert("RGB").resize(visible_img.size, Image.Resampling.LANCZOS)

    visible = np.array(visible_img, dtype=np.float32)
    hidden = np.array(hidden_img, dtype=np.float32)

    visible_gray = 0.299 * visible[..., 0] + 0.587 * visible[..., 1] + 0.114 * visible[..., 2]
    hidden_gray = 0.299 * hidden[..., 0] + 0.587 * hidden[..., 1] + 0.114 * hidden[..., 2]

    r = np.clip(0.45 * visible_gray + 0.55 * hidden_gray, 0, 255)
    g = np.clip(0.95 * visible_gray, 0, 255)
    b = np.clip(0.95 * visible_gray, 0, 255)

    rgb = np.stack([r, g, b], axis=-1).astype(np.uint8)
    payload = {
        "kind": "prism",
        "visible_png_b64": _encode_image_b64(visible_path),
        "hidden_png_b64": _encode_image_b64(hidden_path),
    }
    _save_png_with_payload(Image.fromarray(rgb, mode="RGB"), output_path, payload)


def hide_text_in_image(input_path: str, output_path: str, message: str, key: str) -> None:
    """Hide UTF-8 text in PNG image using RGB-LSB."""
    img = Image.open(input_path).convert("RGBA")
    arr = np.array(img, dtype=np.uint8)

    body = _xor_bytes(message.encode("utf-8"), key)
    header = STEG_MAGIC + len(body).to_bytes(4, "big", signed=False)
    payload = header + body
    bits = np.unpackbits(np.frombuffer(payload, dtype=np.uint8))

    carrier = arr[..., :3].reshape(-1)
    if bits.size > carrier.size:
        raise ValueError(
            f"文本过长，当前图片最多可隐藏 {carrier.size // 8 - len(header)} 字节。"
        )

    carrier[: bits.size] = (carrier[: bits.size] & 0xFE) | bits
    arr[..., :3] = carrier.reshape(arr.shape[0], arr.shape[1], 3)
    payload = {
        "kind": "hide_text",
        "carrier_png_b64": _encode_image_b64(input_path),
    }
    _save_png_with_payload(Image.fromarray(arr, mode="RGBA"), output_path, payload)


def extract_text_from_image(input_path: str, key: str) -> str:
    """Extract UTF-8 text from PNG image written by hide_text_in_image."""
    img = Image.open(input_path).convert("RGBA")
    arr = np.array(img, dtype=np.uint8)
    carrier = arr[..., :3].reshape(-1)
    bits = (carrier & 1).astype(np.uint8)

    header_bits = len(STEG_MAGIC + b"\x00\x00\x00\x00") * 8
    if bits.size < header_bits:
        raise ValueError("图片数据不足，无法读取隐藏头。")

    header = np.packbits(bits[:header_bits]).tobytes()
    magic = header[: len(STEG_MAGIC)]
    if magic != STEG_MAGIC:
        raise ValueError("没有检测到本工具写入的隐藏文本标记。")

    body_len = int.from_bytes(header[len(STEG_MAGIC) : len(STEG_MAGIC) + 4], "big", signed=False)
    body_bits = body_len * 8
    start = header_bits
    end = start + body_bits
    if bits.size < end:
        raise ValueError("图片中的隐藏文本不完整或已损坏。")

    body_enc = np.packbits(bits[start:end]).tobytes()
    body = _xor_bytes(body_enc, key)
    try:
        return body.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("密钥错误或文本数据损坏，无法解码为 UTF-8。") from exc


def split_rgb_channels(input_path: str, output_prefix: str) -> Tuple[str, str, str]:
    """Split RGB channels and save three grayscale PNG files."""
    img = Image.open(input_path).convert("RGB")
    r, g, b = img.split()

    r_path = f"{output_prefix}_R.png"
    g_path = f"{output_prefix}_G.png"
    b_path = f"{output_prefix}_B.png"

    r.save(r_path)
    g.save(g_path)
    b.save(b_path)
    return r_path, g_path, b_path


def merge_rgb_channels(red_path: str, green_path: str, blue_path: str, output_path: str) -> None:
    red = Image.open(red_path).convert("L")
    green = Image.open(green_path).convert("L").resize(red.size, Image.Resampling.NEAREST)
    blue = Image.open(blue_path).convert("L").resize(red.size, Image.Resampling.NEAREST)
    Image.merge("RGB", (red, green, blue)).save(output_path)


def restore_embedded_images(input_path: str, output_dir: str) -> List[str]:
    payload = _read_payload_from_png(input_path)
    kind = payload.get("kind")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    saved: List[str] = []

    if kind == "phantom":
        white = out / "还原_白底图.png"
        black = out / "还原_黑底图.png"
        _decode_image_b64_to_file(payload["white_png_b64"], str(white))
        _decode_image_b64_to_file(payload["black_png_b64"], str(black))
        saved.extend([str(white), str(black)])
    elif kind == "prism":
        visible = out / "还原_可见底图.png"
        hidden = out / "还原_隐藏图.png"
        _decode_image_b64_to_file(payload["visible_png_b64"], str(visible))
        _decode_image_b64_to_file(payload["hidden_png_b64"], str(hidden))
        saved.extend([str(visible), str(hidden)])
    elif kind == "hide_text":
        carrier = out / "还原_载体图.png"
        _decode_image_b64_to_file(payload["carrier_png_b64"], str(carrier))
        saved.append(str(carrier))
    else:
        raise ValueError("当前图片类型暂不支持一键还原。")

    return saved


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Reversible image obfuscation tool")
    parser.add_argument("action", choices=["encode", "decode"], help="encode: original->obfuscated, decode: obfuscated->original")
    parser.add_argument("-i", "--input", required=True, help="Input image path")
    parser.add_argument("-o", "--output", required=True, help="Output image path")
    parser.add_argument("-k", "--key", required=True, help="Secret key (must be identical for decode)")
    parser.add_argument("-b", "--block-size", type=int, default=16, help="Block size in pixels (default: 16)")
    parser.add_argument("-r", "--rounds", type=int, default=3, help="Shuffle/XOR rounds (default: 3)")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.block_size < 2:
        parser.error("--block-size must be >= 2")
    if args.rounds < 1:
        parser.error("--rounds must be >= 1")

    try:
        process_image(
            action=args.action,
            input_path=args.input,
            output_path=args.output,
            key=args.key,
            block_size=args.block_size,
            rounds=args.rounds,
        )
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Done: {args.action} -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
