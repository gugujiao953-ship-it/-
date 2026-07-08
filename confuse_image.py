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
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Tuple, Optional, Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageSequence
from PIL.PngImagePlugin import PngInfo

try:
    import imageio_ffmpeg
except Exception:  # pragma: no cover - optional at import time
    imageio_ffmpeg = None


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

    if action == "encode":
        # Embed reversible parameters as PNG metadata so restore can be
        # diagnosed (parameter match / mismatch / not-this-tool). Key is NOT
        # stored to avoid leaking the secret; only block/rounds/mode/size.
        payload = {
            "kind": "confuse",
            "block": block_size,
            "rounds": rounds,
            "mode": mode,
            "w": out_img.width,
            "h": out_img.height,
        }
        _save_png_with_payload(out_img, output_path, payload)
        return

    save_kwargs = {}
    if "icc_profile" in img.info:
        save_kwargs["icc_profile"] = img.info.get("icc_profile")

    # PNG keeps data lossless so decode can recover exact pixels.
    out_img.save(output_path, **save_kwargs)


def estimate_confuse_strength(block_size: int, rounds: int, width: int, height: int) -> dict:
    """Return an estimate of confusion strength for the UI preview."""
    if block_size < 1:
        block_size = 1
    rows = height // block_size if height > 0 else 0
    cols = width // block_size if width > 0 else 0
    block_count = rows * cols if (rows > 0 and cols > 0) else 0
    total_ops = block_count * max(rounds, 0)
    if total_ops <= 0:
        level = "none"
    elif total_ops < 500:
        level = "low"
    elif total_ops < 5000:
        level = "medium"
    else:
        level = "high"
    level_text = {
        "none": "无（图片过小，仅整图 XOR）",
        "low": "弱（仅打乱少量分块）",
        "medium": "中（分块已充分混洗）",
        "high": "强（分块高度打乱，肉眼难辨）",
    }.get(level, "未知")
    return {
        "block_size": block_size,
        "rounds": rounds,
        "width": width,
        "height": height,
        "block_count": block_count,
        "total_ops": total_ops,
        "level": level,
        "level_text": level_text,
    }


def verify_confuse_reversible(
    input_path: str,
    *,
    key: str,
    block_size: int,
    rounds: int,
    restore_dir: str | None = None,
) -> dict:
    """Encode then decode to prove lossless reversibility.

    Returns a dict with keys: ok, identical, diff_pixels, total_pixels,
    restored_path, encoded_path, size_bytes.
    """
    src = Path(input_path)
    if not src.exists():
        raise ValueError(f"源文件不存在：{input_path}")
    out_dir = Path(restore_dir) if restore_dir else Path(tempfile.mkdtemp(prefix="wb_confuse_"))
    out_dir.mkdir(parents=True, exist_ok=True)
    encoded_path = out_dir / f"{src.stem}_试还原_混淆.png"
    restored_path = out_dir / f"{src.stem}_试还原_还原.png"
    process_image("encode", str(src), str(encoded_path), key, block_size, rounds)
    process_image("decode", str(encoded_path), str(restored_path), key, block_size, rounds)

    orig = Image.open(str(src))
    rest = Image.open(str(restored_path))
    if orig.mode != rest.mode:
        rest = rest.convert(orig.mode)
    a = np.array(orig)
    b = np.array(rest)
    channels = a.shape[2] if a.ndim == 3 else 1
    if a.shape != b.shape:
        return {
            "ok": True, "identical": False, "diff_pixels": -1,
            "total_pixels": int(a.size / channels),
            "restored_path": str(restored_path), "encoded_path": str(encoded_path),
            "size_bytes": encoded_path.stat().st_size,
        }
    diff = int(np.sum(a != b))
    return {
        "ok": True, "identical": diff == 0, "diff_pixels": diff,
        "total_pixels": int(a.size / channels),
        "restored_path": str(restored_path), "encoded_path": str(encoded_path),
        "size_bytes": encoded_path.stat().st_size,
    }


def diagnose_restore(
    input_path: str,
    *,
    key: str,
    block_size: int,
    rounds: int,
) -> dict:
    """Diagnose why a restore (decode) might fail, before running it.

    Returns a dict with keys:
      state: "broken" | "unknown" | "match" | "mismatch"
      reason: human readable explanation
      payload: embedded metadata when present (or None)
    """
    path = Path(input_path)
    if not path.exists():
        return {"state": "broken", "reason": "文件不存在，无法还原。", "payload": None}
    try:
        img = Image.open(str(path))
        img.load()
    except Exception as exc:  # noqa: BLE001
        return {
            "state": "broken",
            "reason": f"文件无法打开，可能已损坏或不是图片：{exc}",
            "payload": None,
        }

    raw = img.info.get(WB_PAYLOAD_TAG)
    if not raw:
        return {
            "state": "unknown",
            "reason": "没有还原标记：可能是旧版生成、非本工具生成，或普通图片。请确认密钥/分块/轮数后尝试还原。",
            "payload": None,
        }
    try:
        data = json.loads(raw)
    except Exception:  # noqa: BLE001
        return {
            "state": "unknown",
            "reason": "还原标记损坏，无法解析。请确认参数后尝试还原。",
            "payload": None,
        }
    if data.get("kind") != "confuse":
        return {
            "state": "unknown",
            "reason": "该文件不是本工具的混淆图（标记为其他类型）。",
            "payload": data,
        }

    p_block = data.get("block")
    p_rounds = data.get("rounds")
    if p_block == block_size and p_rounds == rounds:
        return {
            "state": "match",
            "reason": f"参数匹配（block={block_size}, rounds={rounds}, 模式={data.get('mode')}），可直接还原。",
            "payload": data,
        }
    return {
        "state": "mismatch",
        "reason": f"参数不一致：此图用 block={p_block} rounds={p_rounds} 生成，当前填 block={block_size} rounds={rounds}。请修正后还原。",
        "payload": data,
    }


def create_phantom_image(
    white_path: str,
    black_path: str,
    output_path: str,
    intensity: float = 1.0,
) -> None:
    """
    Create a phantom-tank PNG.

    The result is a transparent grayscale image. On a white background it
    resembles the white image; on a black background it resembles the black
    image. The black image is resized to match the white image.

    *intensity* controls the fusion contrast (default 1.0 keeps the original
    look): values above 1.0 sharpen the separation between the two images,
    values below 1.0 wash them together for a more blended result.
    """
    white_img = Image.open(white_path).convert("L")
    black_img = Image.open(black_path).convert("L").resize(white_img.size, Image.Resampling.LANCZOS)

    white = np.array(white_img, dtype=np.float32)
    black = np.array(black_img, dtype=np.float32)

    # The compositing equations require white-background brightness >= black.
    white = np.maximum(white, black)
    base_alpha = 255.0 - (white - black)
    # Fusion intensity re-centres the alpha contrast around the midpoint.
    alpha = 128.0 + float(intensity) * (base_alpha - 128.0)
    alpha = np.clip(alpha, 0, 255)
    color = np.zeros_like(alpha)

    visible = alpha > 0
    color[visible] = black[visible] * 255.0 / alpha[visible]

    color = np.clip(color, 0, 255).astype(np.uint8)
    alpha_u8 = alpha.astype(np.uint8)
    rgba = np.dstack([color, color, color, alpha_u8])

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


def estimate_stego_capacity(input_path: str) -> int:
    """Return max UTF-8 bytes hideable in the image via RGB-LSB steganography."""
    img = Image.open(input_path).convert("RGBA")
    arr = np.array(img, dtype=np.uint8)
    carrier = arr[..., :3].reshape(-1)
    header_len = len(STEG_MAGIC) + 4
    return max(0, carrier.size // 8 - header_len)


def preview_stego_perturbation(input_path: str, message: str, key: str) -> Image.Image:
    """Encode message then return a magnified difference image (perturbation view).

    The result shows where pixels changed (original vs stego), amplified so the
    otherwise-invisible LSB edits become visible. Raises ValueError if the
    message exceeds capacity (same rule as hide_text_in_image).
    """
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
    encoded = arr.copy()
    enc_carrier = encoded[..., :3].reshape(-1)
    enc_carrier[: bits.size] = (enc_carrier[: bits.size] & 0xFE) | bits
    encoded[..., :3] = enc_carrier.reshape(encoded.shape[0], encoded.shape[1], 3)

    # Magnify per-channel absolute difference so LSB edits become visible.
    diff = np.abs(encoded.astype(int) - arr.astype(int)).astype(np.uint8)
    amp = np.clip(diff.astype(np.int16) * 64, 0, 255).astype(np.uint8)
    return Image.fromarray(amp, mode="RGBA")


def split_rgb_channels(input_path: str, output_prefix: str, channels=("R", "G", "B")) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Split RGB channels and save grayscale PNG files for the selected channels only.

    `channels` is a subset of ("R", "G", "B"). Skipped channels return None.
    """
    img = Image.open(input_path).convert("RGB")
    r, g, b = img.split()
    mapping = {"R": (r, "_R.png"), "G": (g, "_G.png"), "B": (b, "_B.png")}
    results: dict[str, Optional[str]] = {"R": None, "G": None, "B": None}
    for ch in ("R", "G", "B"):
        if ch in channels:
            path = f"{output_prefix}{mapping[ch][1]}"
            mapping[ch][0].save(path)
            results[ch] = path
    return results["R"], results["G"], results["B"]


def merge_rgb_channels(red_path: str, green_path: str, blue_path: str, output_path: str) -> None:
    red = Image.open(red_path).convert("L")
    green = Image.open(green_path).convert("L").resize(red.size, Image.Resampling.NEAREST)
    blue = Image.open(blue_path).convert("L").resize(red.size, Image.Resampling.NEAREST)
    Image.merge("RGB", (red, green, blue)).save(output_path)


def _save_image_by_extension(image: Image.Image, output_path: str, quality: int = 92) -> str:
    target = Path(output_path)
    suffix = target.suffix.lower()
    save_kwargs = {}
    out_img = image

    if suffix in (".jpg", ".jpeg"):
        if out_img.mode not in ("RGB", "L"):
            out_img = out_img.convert("RGB")
        save_kwargs.update({"quality": quality, "optimize": True})
        out_img.save(target, format="JPEG", **save_kwargs)
    elif suffix == ".webp":
        if out_img.mode not in ("RGB", "RGBA", "L"):
            out_img = out_img.convert("RGBA")
        save_kwargs.update({"quality": quality, "method": 6})
        out_img.save(target, format="WEBP", **save_kwargs)
    elif suffix == ".png":
        if out_img.mode not in ("RGB", "RGBA", "L"):
            out_img = out_img.convert("RGBA")
        save_kwargs.update({"optimize": True, "compress_level": 9})
        out_img.save(target, format="PNG", **save_kwargs)
    else:
        out_img.save(target)
    return str(target)


def resize_image(input_path: str, output_path: str, width: int, height: int) -> str:
    """Resize one image to fit within the target box while preserving aspect ratio."""
    if width < 1 and height < 1:
        raise ValueError("宽度和高度至少要填写一个大于 0 的值。")

    with Image.open(input_path) as source:
        image = source.convert("RGBA") if source.mode not in ("RGB", "RGBA", "L") else source.copy()
        src_w, src_h = image.size
        if width < 1:
            scale = height / src_h
            width = max(int(src_w * scale), 1)
        elif height < 1:
            scale = width / src_w
            height = max(int(src_h * scale), 1)

        resized = image.copy()
        resized.thumbnail((width, height), Image.Resampling.LANCZOS)
        if resized.size != (width, height):
            canvas = Image.new("RGBA", (width, height), (255, 255, 255, 0))
            offset = ((width - resized.width) // 2, (height - resized.height) // 2)
            canvas.paste(resized, offset, resized if resized.mode == "RGBA" else None)
            resized = canvas
        return _save_image_by_extension(resized, output_path)


def compress_image(input_path: str, output_path: str, quality: int = 82) -> str:
    """Save one image with stronger compression settings."""
    if quality < 10 or quality > 100:
        raise ValueError("压缩质量请设置在 10 到 100 之间。")
    with Image.open(input_path) as image:
        return _save_image_by_extension(image.copy(), output_path, quality=quality)


def convert_image_format(input_path: str, output_path: str, target_format: str, quality: int = 92) -> str:
    """Convert one image into another format based on the target extension."""
    suffix = target_format.lower().lstrip(".")
    if suffix not in ("png", "jpg", "jpeg", "webp"):
        raise ValueError("当前只支持转换到 PNG / JPG / WEBP。")
    target = Path(output_path)
    if target.suffix.lower() != f".{suffix}":
        target = target.with_suffix(f".{suffix}")
    with Image.open(input_path) as image:
        return _save_image_by_extension(image.copy(), str(target), quality=quality)


def add_text_watermark(input_path: str, output_path: str, text: str, quality: int = 92) -> str:
    """Add a simple text watermark to the bottom-right corner of one image."""
    if not text.strip():
        raise ValueError("水印文字不能为空。")

    with Image.open(input_path) as source:
        base = source.convert("RGBA")
        overlay = Image.new("RGBA", base.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(overlay)
        font_size = max(min(base.size) // 18, 16)
        try:
            font = ImageFont.truetype("msyh.ttc", font_size)
        except Exception:
            font = ImageFont.load_default()
        bbox = draw.textbbox((0, 0), text, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]
        pad = max(font_size // 2, 10)
        x = max(base.width - text_w - pad, 0)
        y = max(base.height - text_h - pad, 0)
        draw.rounded_rectangle(
            (x - pad // 2, y - pad // 3, x + text_w + pad // 2, y + text_h + pad // 3),
            radius=max(font_size // 4, 6),
            fill=(0, 0, 0, 90),
        )
        draw.text((x, y), text, font=font, fill=(255, 255, 255, 170))
        merged = Image.alpha_composite(base, overlay)
        return _save_image_by_extension(merged, output_path, quality=quality)


def crop_image(
    input_path: str,
    output_path: str,
    *,
    left: int = 0,
    top: int = 0,
    right: int = 100,
    bottom: int = 100,
) -> str:
    """Crop an image to a rectangular region."""
    with Image.open(input_path) as img:
        w, h = img.size
        l = max(0, min(left, w - 1))
        t = max(0, min(top, h - 1))
        r = max(l + 1, min(right, w))
        b = max(t + 1, min(bottom, h))
        cropped = img.crop((l, t, r, b))
        return _save_image_by_extension(cropped, output_path)


def rotate_image(
    input_path: str,
    output_path: str,
    *,
    angle: float = 0.0,
) -> str:
    """Rotate an image by an arbitrary angle (degrees), expanding canvas."""
    with Image.open(input_path) as img:
        rotated = img.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
        return _save_image_by_extension(rotated, output_path)


def mirror_image_file(
    input_path: str,
    output_path: str,
    *,
    direction: str = "horizontal",
) -> str:
    """Mirror an image horizontally, vertically, or both."""
    with Image.open(input_path) as img:
        if direction == "horizontal":
            mirrored = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        elif direction == "vertical":
            mirrored = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        elif direction == "both":
            mirrored = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        else:
            raise ValueError("镜像方向仅支持 horizontal / vertical / both。")
        return _save_image_by_extension(mirrored, output_path)


def collage_images(
    input_paths: List[str],
    output_path: str,
    *,
    cols: int = 2,
    cell_width: int = 400,
) -> str:
    """Arrange images in a grid collage."""
    if len(input_paths) < 2:
        raise ValueError("拼图至少需要 2 张图片。")
    if cols < 1:
        raise ValueError("列数必须 >= 1。")
    if cell_width < 20:
        raise ValueError("单格宽度不能小于 20。")

    images: List[Image.Image] = []
    for path in input_paths:
        im = Image.open(path).convert("RGBA")
        scale = cell_width / im.width
        cell_height = max(int(im.height * scale), 1)
        images.append(im.resize((cell_width, cell_height), Image.Resampling.LANCZOS))

    rows = (len(images) + cols - 1) // cols
    first_h = images[0].height
    canvas = Image.new("RGBA", (cols * cell_width, rows * first_h), (255, 255, 255, 255))

    for i, im in enumerate(images):
        r, c = divmod(i, cols)
        # vertically center shorter images within their row
        y_offset = max(0, (first_h - im.height) // 2)
        canvas.paste(im, (c * cell_width, r * first_h + y_offset), im)

    return _save_image_by_extension(canvas, output_path)


def split_nine_grid(
    input_path: str,
    output_dir: str,
    *,
    gap: int = 0,
) -> List[str]:
    """Split an image into a 3x3 grid and save each tile."""
    if gap < 0:
        raise ValueError("间隙不能小于 0。")

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    saved: List[str] = []

    with Image.open(input_path).convert("RGBA") as img:
        w, h = img.size
        tile_w = (w - 2 * gap) // 3
        tile_h = (h - 2 * gap) // 3
        if tile_w < 1 or tile_h < 1:
            raise ValueError("图片太小无法九宫格分割。")

        stem = Path(input_path).stem
        for row in range(3):
            for col in range(3):
                l = col * (tile_w + gap)
                t = row * (tile_h + gap)
                r = l + tile_w
                b = t + tile_h
                tile = img.crop((l, t, r, b))
                path = out / f"{stem}_{row+1}{col+1}.png"
                tile.save(path, format="PNG")
                saved.append(str(path))

    return saved


def stitch_images(
    input_paths: List[str],
    output_path: str,
    *,
    direction: str = "vertical",
    width: int = 800,
    gap: int = 0,
) -> str:
    """Stitch images together vertically or horizontally as a long image."""
    if len(input_paths) < 2:
        raise ValueError("长图拼接至少需要 2 张图片。")
    if direction not in ("vertical", "horizontal"):
        raise ValueError("拼接方向仅支持 vertical / horizontal。")
    if width < 20:
        raise ValueError("统一宽度不能小于 20。")
    if gap < 0:
        raise ValueError("间隙不能小于 0。")

    images: List[Image.Image] = []
    for path in input_paths:
        im = Image.open(path).convert("RGBA")
        scale = width / im.width
        target_h = max(int(im.height * scale), 1)
        images.append(im.resize((width, target_h), Image.Resampling.LANCZOS))

    if direction == "vertical":
        total_w = width
        total_h = sum(im.height for im in images) + gap * (len(images) - 1)
        canvas = Image.new("RGBA", (total_w, total_h), (255, 255, 255, 255))
        y = 0
        for im in images:
            canvas.paste(im, (0, y), im)
            y += im.height + gap
    else:
        total_w = sum(im.width for im in images) + gap * (len(images) - 1)
        total_h = max(im.height for im in images)
        canvas = Image.new("RGBA", (total_w, total_h), (255, 255, 255, 255))
        x = 0
        for im in images:
            y_off = max(0, (total_h - im.height) // 2)
            canvas.paste(im, (x, y_off), im)
            x += im.width + gap

    return _save_image_by_extension(canvas, output_path)


def batch_rename_files(
    input_dir: str,
    *,
    prefix: str = "img_",
    start_num: int = 1,
    padding: int = 3,
) -> List[str]:
    """Rename all image files in a directory to a sequential pattern."""
    inp = Path(input_dir)
    if not inp.is_dir():
        raise ValueError("输入路径不是一个有效目录。")
    img_exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}

    files = sorted([f for f in inp.iterdir() if f.is_file() and f.suffix.lower() in img_exts])
    if not files:
        raise ValueError("目录中没有找到可重命名的图片/GIF 文件。")

    renamed: List[str] = []
    for i, f in enumerate(files):
        new_name = f"{prefix}{start_num + i:0{padding}d}{f.suffix.lower()}"
        new_path = inp / new_name
        if new_path.exists() and new_path != f:
            raise ValueError(f"重命名冲突：目标文件名已存在 {new_path.name}")
        f.rename(new_path)
        renamed.append(str(new_path))

    return renamed


def batch_change_suffix(
    input_dir: str,
    *,
    old_ext: str,
    new_ext: str,
) -> List[str]:
    """Batch change file extensions in a directory."""
    inp = Path(input_dir)
    if not inp.is_dir():
        raise ValueError("输入路径不是一个有效目录。")
    old = old_ext.lower().lstrip(".")
    new = new_ext.lower().lstrip(".")
    if old == new:
        raise ValueError("新旧后缀相同，无需修改。")

    files = sorted([f for f in inp.iterdir() if f.is_file() and f.suffix.lower() == f".{old}"])
    if not files:
        raise ValueError(f"目录中没有找到 .{old} 后缀的文件。")

    changed: List[str] = []
    for f in files:
        new_path = f.with_suffix(f".{new}")
        if new_path.exists():
            raise ValueError(f"目标文件已存在：{new_path.name}")
        f.rename(new_path)
        changed.append(str(new_path))

    return changed


def create_gif_from_images(
    image_paths: List[str],
    output_path: str,
    duration_ms: int = 250,
    loop: int = 0,
) -> str:
    """Create a GIF from multiple image files."""
    if len(image_paths) < 2:
        raise ValueError("至少需要 2 张图片才能合成 GIF。")
    if duration_ms < 20:
        raise ValueError("帧间隔不能小于 20 毫秒。")
    if loop < 0:
        raise ValueError("循环次数不能小于 0。")

    frames: List[Image.Image] = []
    base_size = None
    for path in image_paths:
        frame = Image.open(path).convert("RGBA")
        if base_size is None:
            base_size = frame.size
        elif frame.size != base_size:
            frame = frame.resize(base_size, Image.Resampling.LANCZOS)
        frames.append(frame)

    first, rest = frames[0], frames[1:]
    first.save(
        output_path,
        save_all=True,
        append_images=rest,
        duration=duration_ms,
        loop=loop,
        optimize=False,
        disposal=2,
        format="GIF",
    )
    for frame in frames:
        frame.close()
    return output_path


def video_to_gif(
    input_path: str,
    output_path: str,
    fps: int = 10,
    start_sec: float = 0.0,
    duration_sec: float | None = None,
    width: int = 480,
) -> str:
    """Convert a local video file to GIF with ffmpeg."""
    if fps < 1:
        raise ValueError("帧率不能小于 1。")
    if start_sec < 0:
        raise ValueError("开始时间不能小于 0。")
    if duration_sec is not None and duration_sec <= 0:
        raise ValueError("截取时长必须大于 0。")
    if width < 0:
        raise ValueError("输出宽度不能为负。")
    if imageio_ffmpeg is None:
        raise ValueError("当前环境缺少 imageio_ffmpeg，无法处理视频。")

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    source = Path(input_path)
    target = Path(output_path)
    if not source.exists():
        raise ValueError("视频文件不存在。")
    target.parent.mkdir(parents=True, exist_ok=True)

    scale_part = f"scale={width}:-1:flags=lanczos," if width >= 64 else ""
    filter_chain = (
        f"fps={fps},{scale_part}"
        "split[s0][s1];[s0]palettegen=stats_mode=diff[p];[s1][p]paletteuse=dither=bayer"
    )

    command = [ffmpeg_exe, "-y", "-ss", f"{start_sec:.3f}", "-i", str(source)]
    if duration_sec is not None:
        command.extend(["-t", f"{duration_sec:.3f}"])
    command.extend(["-vf", filter_chain, str(target)])

    run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if run.returncode != 0:
        detail = (run.stderr or run.stdout or "").strip().splitlines()
        tail = detail[-1] if detail else "ffmpeg 执行失败"
        raise ValueError(f"视频转 GIF 失败：{tail}")
    if not target.exists():
        raise ValueError("视频转 GIF 失败，未生成输出文件。")
    return str(target)


def compress_video(
    input_path: str,
    output_path: str,
    *,
    fps: int = 24,
    width: int = 720,
) -> str:
    """Compress a local video to a smaller MP4."""
    if fps < 1:
        raise ValueError("帧率不能小于 1。")
    if width < 0:
        raise ValueError("输出宽度不能为负。")
    if imageio_ffmpeg is None:
        raise ValueError("当前环境缺少 imageio_ffmpeg，无法处理视频。")

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    source = Path(input_path)
    target = Path(output_path)
    if not source.exists():
        raise ValueError("视频文件不存在。")
    target.parent.mkdir(parents=True, exist_ok=True)

    scale_part = f"scale={width}:-2:flags=lanczos," if width >= 64 else ""
    filter_chain = f"fps={fps},{scale_part}format=yuv420p"

    command = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(source),
        "-vf",
        filter_chain,
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "30",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        str(target),
    ]
    run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if run.returncode != 0:
        detail = (run.stderr or run.stdout or "").strip().splitlines()
        tail = detail[-1] if detail else "ffmpeg 执行失败"
        raise ValueError(f"视频压缩失败：{tail}")
    if not target.exists():
        raise ValueError("视频压缩失败，未生成输出文件。")
    return str(target)


def mute_video(
    input_path: str,
    output_path: str,
    *,
    fps: int = 24,
    width: int = 720,
) -> str:
    """Export a muted MP4 from a local video."""
    if fps < 1:
        raise ValueError("帧率不能小于 1。")
    if width < 0:
        raise ValueError("输出宽度不能为负。")
    if imageio_ffmpeg is None:
        raise ValueError("当前环境缺少 imageio_ffmpeg，无法处理视频。")

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    source = Path(input_path)
    target = Path(output_path)
    if not source.exists():
        raise ValueError("视频文件不存在。")
    target.parent.mkdir(parents=True, exist_ok=True)

    scale_part = f"scale={width}:-2:flags=lanczos," if width >= 64 else ""
    filter_chain = f"fps={fps},{scale_part}format=yuv420p"

    command = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(source),
        "-vf",
        filter_chain,
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "23",
        str(target),
    ]
    run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if run.returncode != 0:
        detail = (run.stderr or run.stdout or "").strip().splitlines()
        tail = detail[-1] if detail else "ffmpeg 执行失败"
        raise ValueError(f"视频静音失败：{tail}")
    if not target.exists():
        raise ValueError("视频静音失败，未生成输出文件。")
    return str(target)


def extract_audio(
    input_path: str,
    output_path: str,
    *,
    audio_format: str = "mp3",
) -> str:
    """Extract audio from a local video file."""
    if imageio_ffmpeg is None:
        raise ValueError("当前环境缺少 imageio_ffmpeg，无法处理视频。")
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    source = Path(input_path)
    target = Path(output_path)
    if not source.exists():
        raise ValueError("视频文件不存在。")
    fmt = audio_format.lower().lstrip(".")
    if fmt not in ("mp3", "wav", "aac", "ogg", "flac"):
        raise ValueError("当前支持导出 MP3 / WAV / AAC / OGG / FLAC。")
    if target.suffix.lower() != f".{fmt}":
        target = target.with_suffix(f".{fmt}")
    target.parent.mkdir(parents=True, exist_ok=True)

    command = [ffmpeg_exe, "-y", "-i", str(source), "-vn"]
    if fmt == "mp3":
        command.extend(["-c:a", "libmp3lame", "-b:a", "192k"])
    elif fmt == "aac":
        command.extend(["-c:a", "aac", "-b:a", "192k"])
    elif fmt == "ogg":
        command.extend(["-c:a", "libvorbis", "-b:a", "192k"])
    elif fmt == "flac":
        command.extend(["-c:a", "flac"])
    else:
        command.extend(["-c:a", "pcm_s16le"])
    command.append(str(target))

    run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if run.returncode != 0:
        stderr_text = (run.stderr or run.stdout or "").strip()
        lowered = stderr_text.lower()
        if "does not contain any stream" in lowered or "stream map" in lowered:
            raise ValueError("当前视频没有可提取的音频轨道。")
        detail = stderr_text.splitlines()
        tail = detail[-1] if detail else "ffmpeg 执行失败"
        raise ValueError(f"提取音频失败：{tail}")
    if not target.exists():
        raise ValueError("提取音频失败，未生成输出文件。")
    return str(target)


def extract_video_thumbnail(
    input_path: str,
    output_path: str,
    *,
    time_sec: float = 0.0,
    width: int | None = None,
) -> str:
    """Extract a single-frame screenshot/cover from a video."""
    if time_sec < 0:
        raise ValueError("截取时间不能小于 0。")
    if imageio_ffmpeg is None:
        raise ValueError("当前环境缺少 imageio_ffmpeg，无法处理视频。")
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    source = Path(input_path)
    target = Path(output_path)
    if not source.exists():
        raise ValueError("视频文件不存在。")
    target.parent.mkdir(parents=True, exist_ok=True)

    command = [ffmpeg_exe, "-y", "-ss", f"{time_sec:.3f}", "-i", str(source), "-vframes", "1"]
    if width is not None:
        command.extend(["-vf", f"scale={width}:-2:flags=lanczos"])
    command.append(str(target))

    run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if run.returncode != 0:
        detail = (run.stderr or run.stdout or "").strip().splitlines()
        tail = detail[-1] if detail else "ffmpeg 执行失败"
        raise ValueError(f"视频截图失败：{tail}")
    if not target.exists():
        raise ValueError("视频截图失败，未生成输出文件。")
    return str(target)


def probe_video_meta(input_path: str) -> dict:
    """Use ffmpeg to read source video metadata.

    Returns a dict with keys: duration (float, seconds), width, height (int),
    codec (str), fps (float), has_audio (bool), audio_codec (str|None).
    Raises ValueError when the file is missing or dimensions cannot be read.
    """
    if imageio_ffmpeg is None:
        raise ValueError("当前环境缺少 imageio_ffmpeg，无法处理视频。")
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    source = Path(input_path)
    if not source.exists():
        raise ValueError(f"视频文件不存在：{input_path}")
    run = subprocess.run(
        [ffmpeg_exe, "-i", str(source)],
        capture_output=True, text=True, encoding="utf-8", errors="ignore",
    )
    text = (run.stderr or run.stdout or "")
    lines = text.splitlines()

    duration = 0.0
    for line in lines:
        dm = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", line)
        if dm:
            duration = int(dm.group(1)) * 3600 + int(dm.group(2)) * 60 + float(dm.group(3))
            break

    width = height = 0
    codec = ""
    fps = 0.0
    for line in lines:
        if "Video:" not in line:
            continue
        cm = re.search(r"Video:\s*([^,(]+?)(?:\s*\([^)]*\))*,\s*[^,]+,\s*(\d+)x(\d+)", line)
        if cm:
            codec = cm.group(1).strip()
            width = int(cm.group(2))
            height = int(cm.group(3))
        fm = re.search(r"(\d+(?:\.\d+)?)\s*fps", line)
        if fm:
            fps = float(fm.group(1))
        else:
            tm = re.search(r"(\d+(?:\.\d+)?)\s*tbr", line)
            if tm:
                fps = float(tm.group(1))
        break

    has_audio = False
    audio_codec = None
    for line in lines:
        if "Audio:" not in line:
            continue
        am = re.search(r"Audio:\s*([^,(]+)", line)
        if am:
            has_audio = True
            audio_codec = am.group(1).strip()
        break

    if width <= 0 or height <= 0:
        raise ValueError("无法读取源视频尺寸，请检查视频文件是否有效。")
    return {
        "duration": duration,
        "width": width,
        "height": height,
        "codec": codec,
        "fps": fps,
        "has_audio": has_audio,
        "audio_codec": audio_codec,
    }


def analyze_concat_compatibility(metas: list) -> dict:
    """Analyze whether a list of video metas (from ``probe_video_meta``) are
    uniform enough for a plain concat, or need re-encoding to unify.

    Pure function: easy to unit-test without ffmpeg.
    """
    if not metas:
        return {
            "ok": False, "consistent": False, "resolution_uniform": False,
            "frame_rate_uniform": False, "codec_uniform": False, "audio_uniform": False,
            "resolutions": [], "fps_values": [], "codecs": [], "audio_states": [],
            "warnings": ["未选择视频"], "summary": "未选择视频",
        }
    resolutions: set = set()
    fps_set: set = set()
    codecs: set = set()
    audio_states: list = []
    for m in metas:
        resolutions.add((int(m.get("width", 0)), int(m.get("height", 0))))
        fps_set.add(round(float(m.get("fps", 0) or 0), 3))
        codecs.add((m.get("codec") or "").lower())
        audio_states.append(bool(m.get("has_audio")))

    fps_known = {f for f in fps_set if f > 0}
    res_uniform = len(resolutions) <= 1
    fps_uniform = len(fps_known) <= 1
    codec_uniform = len(codecs) <= 1
    audio_uniform = len(set(audio_states)) <= 1
    consistent = res_uniform and fps_uniform and codec_uniform and audio_uniform

    warnings = []
    if len(metas) < 2:
        warnings.append("至少需要 2 个视频才能拼接")
    if not res_uniform:
        warnings.append("分辨率不一致：" + "、".join(f"{w}×{h}" for w, h in sorted(resolutions)))
    if not fps_uniform:
        warnings.append("帧率不一致：" + "、".join(str(f) for f in sorted(fps_known)))
    if not codec_uniform:
        warnings.append("编码不一致：" + "、".join(sorted(codecs)))
    if not audio_uniform:
        warnings.append("音轨不一致：部分片段有声音、部分没有")

    summary = (
        "✓ 各段参数完全一致，可直接无损顺序拼接"
        if consistent
        else "⚠ 参数不一致，拼接时将统一重编码（统一宽度 / FPS / H.264 / 音频处理）"
    )
    return {
        "ok": len(metas) >= 2,
        "consistent": consistent,
        "resolution_uniform": res_uniform,
        "frame_rate_uniform": fps_uniform,
        "codec_uniform": codec_uniform,
        "audio_uniform": audio_uniform,
        "resolutions": [list(r) for r in resolutions],
        "fps_values": sorted(fps_known),
        "codecs": sorted(codecs),
        "audio_states": audio_states,
        "warnings": warnings,
        "summary": summary,
    }


def concat_videos(
    input_paths: List[str],
    output_path: str,
    *,
    fps: int = 24,
    width: int = 720,
) -> str:
    """Concatenate multiple local videos into one MP4.

    Unlike a naive concat demuxer (which requires identical stream parameters),
    this re-encodes every segment to a unified ``fps``/``width`` first, then
    concatenates the normalized temporaries. Audio is unified too: if any segment
    has audio, silent tracks are padded for the ones without; if no segment has
    audio, the output is audio-free.
    """
    if len(input_paths) < 2:
        raise ValueError("至少需要 2 个视频文件才能拼接。")
    if fps < 1:
        raise ValueError("帧率不能小于 1。")
    if width < 64:
        raise ValueError("输出宽度不能小于 64。")
    if imageio_ffmpeg is None:
        raise ValueError("当前环境缺少 imageio_ffmpeg，无法处理视频。")
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    for p in input_paths:
        if not Path(p).exists():
            raise ValueError(f"视频文件不存在：{p}")

    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    # Probe every segment so we know how to unify audio.
    metas = []
    for p in input_paths:
        try:
            metas.append(probe_video_meta(p))
        except Exception as exc:  # noqa: BLE001 - surface a friendly message
            raise ValueError(f"无法读取视频信息：{Path(p).name}（{exc}）")

    any_audio = any(m["has_audio"] for m in metas)

    with tempfile.TemporaryDirectory(prefix="concat_") as tmpdir:
        tmpdir_p = Path(tmpdir)
        temps = []
        for i, p in enumerate(input_paths):
            tp = tmpdir_p / f"seg_{i:03d}.mp4"
            vf = f"fps={fps},scale={width}:-2:flags=lanczos,format=yuv420p"
            cmd: list = [ffmpeg_exe, "-y", "-i", str(p)]
            if any_audio:
                if not metas[i]["has_audio"]:
                    dur = metas[i]["duration"] or 1.0
                    cmd += ["-f", "lavfi", "-i", f"anullsrc=channel_layout=stereo:sample_rate=44100:duration={dur:.3f}"]
                cmd += [
                    "-vf", vf,
                    "-c:v", "libx264", "-preset", "medium", "-crf", "23",
                    "-c:a", "aac", "-b:a", "128k", "-shortest",
                    str(tp),
                ]
            else:
                cmd += [
                    "-vf", vf,
                    "-c:v", "libx264", "-preset", "medium", "-crf", "23",
                    "-an",
                    str(tp),
                ]
            run = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
            if run.returncode != 0:
                detail = (run.stderr or run.stdout or "").strip().splitlines()
                tail = detail[-1] if detail else "ffmpeg 执行失败"
                raise ValueError(f"视频预处理失败（第 {i + 1} 段）：{tail}")
            if not tp.exists():
                raise ValueError(f"视频预处理失败（第 {i + 1} 段），未生成临时文件。")
            temps.append(tp)

        # Concat the normalized temporaries (parameters now identical -> safe copy).
        concat_file = tmpdir_p / "list.concat.txt"
        lines = [f"file '{Path(t).resolve().as_posix()}'" for t in temps]
        concat_file.write_text("\n".join(lines), encoding="utf-8")

        command = [
            ffmpeg_exe, "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_file),
            "-c", "copy",
            str(target),
        ]
        run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if run.returncode != 0:
            detail = (run.stderr or run.stdout or "").strip().splitlines()
            tail = detail[-1] if detail else "ffmpeg 执行失败"
            raise ValueError(f"视频拼接失败：{tail}")
        if not target.exists():
            raise ValueError("视频拼接失败，未生成输出文件。")
    return str(target)


def rotate_video(
    input_path: str,
    output_path: str,
    *,
    angle: str = "90",
    fps: int = 24,
    width: int = 720,
) -> str:
    """Rotate a video by 90/180/270 degrees or flip (hflip, vflip)."""
    valid_angles = {"90", "180", "270", "hflip", "vflip"}
    if angle not in valid_angles:
        raise ValueError(f"旋转角度仅支持: {', '.join(sorted(valid_angles))}")
    if fps < 1:
        raise ValueError("帧率不能小于 1。")
    if width < 64:
        raise ValueError("输出宽度不能小于 64。")
    if imageio_ffmpeg is None:
        raise ValueError("当前环境缺少 imageio_ffmpeg，无法处理视频。")
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    source = Path(input_path)
    target = Path(output_path)
    if not source.exists():
        raise ValueError("视频文件不存在。")
    target.parent.mkdir(parents=True, exist_ok=True)

    if angle == "90":
        vf = f"transpose=1,fps={fps},format=yuv420p"
    elif angle == "180":
        vf = f"transpose=2,transpose=2,fps={fps},format=yuv420p"
    elif angle == "270":
        vf = f"transpose=2,fps={fps},format=yuv420p"
    elif angle == "hflip":
        vf = f"hflip,scale={width}:-2:flags=lanczos,format=yuv420p"
    else:  # vflip
        vf = f"vflip,scale={width}:-2:flags=lanczos,format=yuv420p"

    command = [
        ffmpeg_exe, "-y", "-i", str(source),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "medium", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        str(target),
    ]
    run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if run.returncode != 0:
        detail = (run.stderr or run.stdout or "").strip().splitlines()
        tail = detail[-1] if detail else "ffmpeg 执行失败"
        raise ValueError(f"视频旋转失败：{tail}")
    if not target.exists():
        raise ValueError("视频旋转失败，未生成输出文件。")
    return str(target)


def mirror_video(
    input_path: str,
    output_path: str,
    *,
    direction: str = "horizontal",
    width: int = 720,
) -> str:
    """Mirror a video horizontally, vertically, or both."""
    if direction not in ("horizontal", "vertical", "both"):
        raise ValueError("镜像方向仅支持 horizontal / vertical / both。")
    if width < 64:
        raise ValueError("输出宽度不能小于 64。")
    if imageio_ffmpeg is None:
        raise ValueError("当前环境缺少 imageio_ffmpeg，无法处理视频。")
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    source = Path(input_path)
    target = Path(output_path)
    if not source.exists():
        raise ValueError("视频文件不存在。")
    target.parent.mkdir(parents=True, exist_ok=True)

    if direction == "horizontal":
        vf = f"hflip,scale={width}:-2:flags=lanczos,format=yuv420p"
    elif direction == "vertical":
        vf = f"vflip,scale={width}:-2:flags=lanczos,format=yuv420p"
    else:
        vf = f"hflip,vflip,scale={width}:-2:flags=lanczos,format=yuv420p"

    command = [
        ffmpeg_exe, "-y", "-i", str(source),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "medium", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        str(target),
    ]
    run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if run.returncode != 0:
        detail = (run.stderr or run.stdout or "").strip().splitlines()
        tail = detail[-1] if detail else "ffmpeg 执行失败"
        raise ValueError(f"视频镜像失败：{tail}")
    if not target.exists():
        raise ValueError("视频镜像失败，未生成输出文件。")
    return str(target)


def _video_scale_filter(width: int, height: int, strategy: str) -> str:
    """Build the ffmpeg video filter for a target resolution.

    strategy:
      - "stretch"  : 直接缩放到目标宽高，可能变形（原默认行为）。
      - "letterbox": 等比缩放到目标框内，剩余区域填充黑边（保持完整画面）。
      - "crop"     : 等比放大到覆盖目标，再居中裁切，填满无黑边。
    """
    if strategy == "letterbox":
        return (
            f"scale={width}:-2:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black"
        )
    if strategy == "crop":
        return (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height}"
        )
    return f"scale={width}:{height}:flags=lanczos"


def _probe_video_dimensions(input_path: str) -> tuple[int, int]:
    """Use ffmpeg to read the source video width/height."""
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    source = Path(input_path)
    run = subprocess.run(
        [ffmpeg_exe, "-i", str(source)],
        capture_output=True, text=True, encoding="utf-8", errors="ignore",
    )
    text = (run.stderr or run.stdout or "")
    match = re.search(r"Stream #0:\d+(?:\([^)]*\))?:\s*Video:.*?(\d+)x(\d+)", text)
    if not match:
        raise ValueError("无法读取源视频尺寸，请检查视频文件是否有效。")
    return int(match.group(1)), int(match.group(2))


def resize_video(
    input_path: str,
    output_path: str,
    *,
    width: int = 1920,
    height: int = 0,
    strategy: str = "stretch",
) -> str:
    """Resize a video to a target resolution.

    - 当 height <= 0 时，按源视频比例自动计算高度（保持宽高比）。
    - strategy 控制比例不一致时的处理方式：stretch / letterbox / crop。
    """
    if width < 64:
        raise ValueError("输出宽度不能小于 64。")
    if strategy not in ("stretch", "letterbox", "crop"):
        raise ValueError("未知的缩放策略。")
    if imageio_ffmpeg is None:
        raise ValueError("当前环境缺少 imageio_ffmpeg，无法处理视频。")
    source = Path(input_path)
    target = Path(output_path)
    if not source.exists():
        raise ValueError("视频文件不存在。")

    if height is None or height <= 0:
        src_w, src_h = _probe_video_dimensions(str(source))
        if src_w <= 0 or src_h <= 0:
            raise ValueError("源视频尺寸无效，无法自动计算高度。")
        height = max(64, int(round(width * src_h / src_w / 2) * 2))
    if height < 64:
        raise ValueError("输出高度不能小于 64。")

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    target.parent.mkdir(parents=True, exist_ok=True)
    vf = _video_scale_filter(width, height, strategy) + ",format=yuv420p"

    command = [
        ffmpeg_exe, "-y", "-i", str(source),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "medium", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        str(target),
    ]
    run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if run.returncode != 0:
        detail = (run.stderr or run.stdout or "").strip().splitlines()
        tail = detail[-1] if detail else "ffmpeg 执行失败"
        raise ValueError(f"视频改分辨率失败：{tail}")
    if not target.exists():
        raise ValueError("视频改分辨率失败，未生成输出文件。")
    return str(target)


def replace_audio(
    input_path: str,
    audio_path: str,
    output_path: str,
) -> str:
    """Replace the audio track of a video with audio from another file."""
    if imageio_ffmpeg is None:
        raise ValueError("当前环境缺少 imageio_ffmpeg，无法处理视频。")
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    video_source = Path(input_path)
    audio_source = Path(audio_path)
    target = Path(output_path)
    if not video_source.exists():
        raise ValueError("视频文件不存在。")
    if not audio_source.exists():
        raise ValueError("音频文件不存在。")
    target.parent.mkdir(parents=True, exist_ok=True)

    command = [
        ffmpeg_exe, "-y",
        "-i", str(video_source),
        "-i", str(audio_source),
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k",
        "-map", "0:v:0", "-map", "1:a:0",
        "-shortest",
        str(target),
    ]
    run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if run.returncode != 0:
        stderr_text = (run.stderr or run.stdout or "").strip()
        lowered = stderr_text.lower()
        if "does not contain any stream" in lowered or "stream map" in lowered:
            raise ValueError("音频文件可能无效或没有可用的音频流。")
        detail = stderr_text.splitlines()
        tail = detail[-1] if detail else "ffmpeg 执行失败"
        raise ValueError(f"替换音轨失败：{tail}")
    if not target.exists():
        raise ValueError("替换音轨失败，未生成输出文件。")
    return str(target)


def extract_video_frames(
    input_path: str,
    output_dir: str,
    *,
    fps: int = 2,
    start_sec: float = 0.0,
    duration_sec: float | None = None,
    width: int | None = None,
    prefix: str = "frame",
) -> List[str]:
    """Extract sampled PNG frames from a local video with ffmpeg."""
    if fps < 1:
        raise ValueError("抽帧频率不能小于 1。")
    if start_sec < 0:
        raise ValueError("开始时间不能小于 0。")
    if duration_sec is not None and duration_sec <= 0:
        raise ValueError("截取时长必须大于 0。")
    if width is not None and width < 64:
        raise ValueError("输出宽度不能小于 64。")
    if imageio_ffmpeg is None:
        raise ValueError("当前环境缺少 imageio_ffmpeg，无法处理视频。")

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    source = Path(input_path)
    out_dir = Path(output_dir)
    if not source.exists():
        raise ValueError("视频文件不存在。")
    out_dir.mkdir(parents=True, exist_ok=True)

    filters = [f"fps={fps}"]
    if width is not None:
        filters.append(f"scale={width}:-1:flags=lanczos")

    output_pattern = out_dir / f"{prefix}_%03d.png"
    command = [ffmpeg_exe, "-y", "-ss", f"{start_sec:.3f}", "-i", str(source)]
    if duration_sec is not None:
        command.extend(["-t", f"{duration_sec:.3f}"])
    command.extend(["-vf", ",".join(filters), str(output_pattern)])

    run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if run.returncode != 0:
        detail = (run.stderr or run.stdout or "").strip().splitlines()
        tail = detail[-1] if detail else "ffmpeg 执行失败"
        raise ValueError(f"视频拆帧失败：{tail}")

    saved = [str(path) for path in sorted(out_dir.glob(f"{prefix}_*.png"))]
    if not saved:
        raise ValueError("视频拆帧失败，未生成任何图片。")
    return saved


def extract_gif_frames(input_path: str, output_dir: str, prefix: str = "frame") -> List[str]:
    """Extract all frames from a GIF into PNG files."""
    gif = Image.open(input_path)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    saved: List[str] = []
    for index, frame in enumerate(ImageSequence.Iterator(gif), start=1):
        rgba = frame.convert("RGBA")
        path = out / f"{prefix}_{index:03d}.png"
        rgba.save(path)
        saved.append(str(path))
    gif.close()

    if not saved:
        raise ValueError("没有从 GIF 中读取到有效帧。")
    return saved


def change_gif_speed(
    input_path: str,
    output_path: str,
    duration_ms: int = 120,
    loop: int = 0,
    factor: Optional[float] = None,
) -> str:
    """Rebuild a GIF with adjusted playback speed.

    When *factor* is provided, each frame's original duration is multiplied by
    *factor* (clamped to >= 20 ms) so the original per-frame rhythm is
    preserved. factor < 1 makes it faster, factor > 1 makes it slower, and
    factor == 1 keeps the original timing. When *factor* is None the legacy
    behaviour applies a single uniform *duration_ms* to every frame (used by
    the batch path).
    """
    if loop < 0:
        raise ValueError("循环次数不能小于 0。")
    if factor is not None:
        if factor <= 0:
            raise ValueError("调速倍率必须大于 0。")
    elif duration_ms < 20:
        raise ValueError("帧间隔不能小于 20 毫秒。")

    durations: List[int] = []
    frames: List[Image.Image] = []
    with Image.open(input_path) as gif:
        for frame in ImageSequence.Iterator(gif):
            frames.append(frame.convert("RGBA"))
            original = int(frame.info.get("duration", 100) or 100)
            if factor is not None:
                durations.append(max(20, round(original * float(factor))))
            else:
                durations.append(duration_ms)
    if len(frames) < 1:
        raise ValueError("GIF 中没有可处理的帧。")

    first, rest = frames[0], frames[1:]
    first.save(
        output_path,
        save_all=True,
        append_images=rest,
        duration=durations,
        loop=loop,
        optimize=False,
        disposal=2,
        format="GIF",
    )
    return output_path


def compress_gif(
    input_path: str,
    output_path: str,
    *,
    width: int = 480,
    duration_ms: int | None = None,
    loop: int = 0,
) -> str:
    """Resize and optimize a GIF to reduce output size."""
    if width < 64:
        raise ValueError("输出宽度不能小于 64。")
    if duration_ms is not None and duration_ms < 20:
        raise ValueError("帧间隔不能小于 20 毫秒。")
    if loop < 0:
        raise ValueError("循环次数不能小于 0。")

    with Image.open(input_path) as gif:
        frames: List[Image.Image] = []
        durations: List[int] = []
        for frame in ImageSequence.Iterator(gif):
            rgba = frame.convert("RGBA")
            scale = width / rgba.width
            target_height = max(int(rgba.height * scale), 1)
            resized = rgba.resize((width, target_height), Image.Resampling.LANCZOS)
            frames.append(resized)
            durations.append(duration_ms or int(frame.info.get("duration", 100)))

    if not frames:
        raise ValueError("GIF 中没有可处理的帧。")

    first, rest = frames[0], frames[1:]
    first.save(
        output_path,
        save_all=True,
        append_images=rest,
        duration=durations,
        loop=loop,
        optimize=True,
        disposal=2,
        format="GIF",
    )
    return output_path


def reverse_gif(input_path: str, output_path: str, loop: int = 0) -> str:
    """Reverse a GIF frame-by-frame."""
    if loop < 0:
        raise ValueError("循环次数不能小于 0。")

    with Image.open(input_path) as gif:
        frames: List[Image.Image] = []
        durations: List[int] = []
        for frame in ImageSequence.Iterator(gif):
            frames.append(frame.convert("RGBA"))
            durations.append(int(frame.info.get("duration", 100)))
    if len(frames) < 2:
        raise ValueError("GIF 帧数不足（至少需要 2 帧才能倒放）。")

    frames.reverse()
    durations.reverse()

    first, rest = frames[0], frames[1:]
    first.save(
        output_path,
        save_all=True,
        append_images=rest,
        duration=durations,
        loop=loop,
        optimize=False,
        disposal=2,
        format="GIF",
    )
    return output_path


def trim_gif_duration(
    input_path: str,
    output_path: str,
    *,
    start_sec: float = 0.0,
    duration_sec: float | None = None,
    loop: int = 0,
) -> str:
    """Trim a GIF by start time and duration, preserving original frame durations."""
    if start_sec < 0:
        raise ValueError("开始时间不能小于 0。")
    if duration_sec is not None and duration_sec <= 0:
        raise ValueError("截取时长必须大于 0。")
    if loop < 0:
        raise ValueError("循环次数不能小于 0。")

    with Image.open(input_path) as gif:
        all_frames: List[Image.Image] = []
        all_durations: List[int] = []
        for frame in ImageSequence.Iterator(gif):
            all_frames.append(frame.convert("RGBA"))
            all_durations.append(int(frame.info.get("duration", 100)))
    if not all_frames:
        raise ValueError("GIF 中没有可处理的帧。")

    total_ms = sum(all_durations)
    start_ms = start_sec * 1000
    end_ms = start_ms + (duration_sec * 1000 if duration_sec is not None else total_ms)

    selected_frames: List[Image.Image] = []
    selected_durations: List[int] = []
    elapsed = 0.0
    for i, dur in enumerate(all_durations):
        frame_end = elapsed + dur
        if frame_end <= start_ms:
            elapsed = frame_end
            continue
        if elapsed >= end_ms:
            break
        selected_frames.append(all_frames[i])
        selected_durations.append(dur)
        elapsed = frame_end

    if len(selected_frames) < 2:
        raise ValueError(f"截取范围内帧数不足（仅 {len(selected_frames)} 帧），无法构成 GIF。请调整开始时间或时长。")

    first, rest = selected_frames[0], selected_frames[1:]
    first.save(
        output_path,
        save_all=True,
        append_images=rest,
        duration=selected_durations,
        loop=loop,
        optimize=False,
        disposal=2,
        format="GIF",
    )
    return output_path


def extract_gif_first_frame(input_path: str, output_path: str) -> str:
    """Extract the first frame of a GIF as PNG."""
    with Image.open(input_path) as gif:
        first_frame = ImageSequence.Iterator(gif)
        frame = next(first_frame)
        frame.convert("RGBA").save(output_path, format="PNG")
    return output_path


def extract_gif_frame(input_path: str, output_path: str, *, frame_index: int = 1) -> str:
    """Extract a specific frame from a GIF as PNG (1-based index)."""
    if frame_index < 1:
        raise ValueError("帧序号从 1 开始。")

    with Image.open(input_path) as gif:
        frames = list(ImageSequence.Iterator(gif))
    if frame_index > len(frames):
        raise ValueError(f"帧序号 {frame_index} 超出范围（GIF 共 {len(frames)} 帧）。")

    frames[frame_index - 1].convert("RGBA").save(output_path, format="PNG")
    return output_path


def merge_gifs(
    input_paths: List[str],
    output_path: str,
    *,
    duration_ms: int | None = None,
    loop: int = 0,
) -> str:
    """Merge multiple GIF files into one, optionally overriding per-frame duration."""
    if len(input_paths) < 2:
        raise ValueError("至少需要 2 个 GIF 文件才能合并。")
    if duration_ms is not None and duration_ms < 20:
        raise ValueError("帧间隔不能小于 20 毫秒。")
    if loop < 0:
        raise ValueError("循环次数不能小于 0。")

    all_frames: List[Image.Image] = []
    all_durations: List[int] = []

    for path in input_paths:
        src = Path(path)
        if not src.exists():
            raise ValueError(f"找不到 GIF 文件：{src}")
        with Image.open(src) as gif:
            for frame in ImageSequence.Iterator(gif):
                all_frames.append(frame.convert("RGBA"))
                all_durations.append(duration_ms or int(frame.info.get("duration", 100)))

    if len(all_frames) < 2:
        raise ValueError("合并后帧数不足（至少需要 2 帧）。")

    first, rest = all_frames[0], all_frames[1:]
    first.save(
        output_path,
        save_all=True,
        append_images=rest,
        duration=all_durations,
        loop=loop,
        optimize=False,
        disposal=2,
        format="GIF",
    )
    return output_path


def resize_gif(
    input_path: str,
    output_path: str,
    *,
    width: int = 480,
    height: int = 360,
    duration_ms: int | None = None,
    loop: int = 0,
) -> str:
    """Resize every frame of a GIF to a target width and height."""
    if width < 4 or height < 4:
        raise ValueError("输出宽高不能小于 4。")
    if duration_ms is not None and duration_ms < 20:
        raise ValueError("帧间隔不能小于 20 毫秒。")
    if loop < 0:
        raise ValueError("循环次数不能小于 0。")

    size = (width, height)
    with Image.open(input_path) as gif:
        frames: List[Image.Image] = []
        durations: List[int] = []
        for frame in ImageSequence.Iterator(gif):
            rgba = frame.convert("RGBA")
            resized = rgba.resize(size, Image.Resampling.LANCZOS)
            frames.append(resized)
            durations.append(duration_ms or int(frame.info.get("duration", 100)))

    if not frames:
        raise ValueError("GIF 中没有可处理的帧。")

    first, rest = frames[0], frames[1:]
    first.save(
        output_path,
        save_all=True,
        append_images=rest,
        duration=durations,
        loop=loop,
        optimize=True,
        disposal=2,
        format="GIF",
    )
    return output_path


def create_video_from_images(
    image_paths: List[str],
    output_path: str,
    *,
    fps: int = 12,
    width: int = 720,
    durations: Optional[List[float]] = None,
) -> str:
    """Create a local MP4 video from multiple image files with ffmpeg.

    By default every image is shown for ``1/fps`` seconds. When *durations* is
    given (one float per image, all > 0) each image gets its own on-screen
    stay time, which is what gives an image-sequence its rhythm.
    """
    if len(image_paths) < 2:
        raise ValueError("至少需要 2 张图片才能合成视频。")
    if width < 0:
        raise ValueError("输出宽度不能为负。")
    if imageio_ffmpeg is None:
        raise ValueError("当前环境缺少 imageio_ffmpeg，无法处理视频。")

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    for raw_path in image_paths:
        if not Path(raw_path).exists():
            raise ValueError(f"找不到输入图片：{raw_path}")

    if durations is not None:
        if len(durations) != len(image_paths):
            raise ValueError("停留时长数量必须与图片数量一致。")
        if any(d <= 0 for d in durations):
            raise ValueError("每张图片的停留时长必须大于 0。")

    with tempfile.TemporaryDirectory(prefix="img2video_") as temp_dir:
        temp_root = Path(temp_dir)
        temp_frames: List[Path] = []
        for index, raw_path in enumerate(image_paths, start=1):
            temp_file = temp_root / f"frame_{index:04d}.png"
            with Image.open(raw_path) as frame:
                frame.convert("RGBA").save(temp_file)
            temp_frames.append(temp_file)

        if width <= 0:
            with Image.open(image_paths[0]) as first:
                width = first.width
        if width < 2:
            width = 2
        filter_chain = f"scale={width}:-2:flags=lanczos,format=yuv420p"
        if durations is not None:
            list_path = temp_root / "list.txt"
            with open(list_path, "w", encoding="utf-8") as list_file:
                for temp_file, duration in zip(temp_frames, durations):
                    list_file.write(f"file '{temp_file.as_posix()}'\n")
                    list_file.write(f"duration {duration}\n")
            command = [
                ffmpeg_exe,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(list_path),
                "-vf",
                filter_chain,
                "-pix_fmt",
                "yuv420p",
                str(target),
            ]
        else:
            if fps < 1:
                raise ValueError("帧率不能小于 1。")
            command = [
                ffmpeg_exe,
                "-y",
                "-framerate",
                str(fps),
                "-i",
                str(temp_root / "frame_%04d.png"),
                "-vf",
                filter_chain,
                "-pix_fmt",
                "yuv420p",
                str(target),
            ]
        run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if run.returncode != 0:
            detail = (run.stderr or run.stdout or "").strip().splitlines()
            tail = detail[-1] if detail else "ffmpeg 执行失败"
            raise ValueError(f"图片转视频失败：{tail}")

    if not target.exists():
        raise ValueError("图片转视频失败，未生成输出文件。")
    return str(target)


def gif_to_video(
    input_path: str,
    output_path: str,
    *,
    fps: int = 12,
    width: int = 720,
) -> str:
    """Convert a GIF into a local MP4 video."""
    if fps < 1:
        raise ValueError("帧率不能小于 1。")
    if width < 64:
        raise ValueError("输出宽度不能小于 64。")
    if imageio_ffmpeg is None:
        raise ValueError("当前环境缺少 imageio_ffmpeg，无法处理视频。")

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    source = Path(input_path)
    target = Path(output_path)
    if not source.exists():
        raise ValueError("GIF 文件不存在。")
    target.parent.mkdir(parents=True, exist_ok=True)

    total_ms = 0
    with Image.open(source) as gif:
        for frame in ImageSequence.Iterator(gif):
            total_ms += int(frame.info.get("duration", 100))
    total_sec = max(total_ms / 1000.0, 0.1)

    command = [
        ffmpeg_exe,
        "-y",
        "-ignore_loop",
        # Ignore embedded GIF loop metadata so ffmpeg consumes only one pass.
        "1",
        "-i",
        str(source),
        "-t",
        f"{total_sec:.3f}",
        "-vf",
        f"fps={fps},scale={width}:-2:flags=lanczos,format=yuv420p",
        "-pix_fmt",
        "yuv420p",
        str(target),
    ]
    try:
        run = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=max(30, int(total_sec * 10)),
        )
    except subprocess.TimeoutExpired:
        if target.exists():
            target.unlink(missing_ok=True)
        raise ValueError("GIF 转视频超时，已停止生成，避免输出异常膨胀。")
    if run.returncode != 0:
        if target.exists():
            target.unlink(missing_ok=True)
        detail = (run.stderr or run.stdout or "").strip().splitlines()
        tail = detail[-1] if detail else "ffmpeg 执行失败"
        raise ValueError(f"GIF 转视频失败：{tail}")
    if not target.exists():
        raise ValueError("GIF 转视频失败，未生成输出文件。")
    return str(target)


def trim_video(
    input_path: str,
    output_path: str,
    *,
    start_sec: float = 0.0,
    duration_sec: float = 3.0,
    fps: int = 24,
    width: int = 720,
) -> str:
    """Trim a local video clip into a shorter MP4."""
    if start_sec < 0:
        raise ValueError("开始时间不能小于 0。")
    if duration_sec <= 0:
        raise ValueError("截取时长必须大于 0。")
    if fps < 1:
        raise ValueError("帧率不能小于 1。")
    if width < 0:
        raise ValueError("输出宽度不能为负。")
    if imageio_ffmpeg is None:
        raise ValueError("当前环境缺少 imageio_ffmpeg，无法处理视频。")

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    source = Path(input_path)
    target = Path(output_path)
    if not source.exists():
        raise ValueError("视频文件不存在。")
    target.parent.mkdir(parents=True, exist_ok=True)

    scale_part = f"scale={width}:-2:flags=lanczos," if width >= 64 else ""
    filter_chain = f"fps={fps},{scale_part}format=yuv420p"

    command = [
        ffmpeg_exe,
        "-y",
        "-ss",
        f"{start_sec:.3f}",
        "-t",
        f"{duration_sec:.3f}",
        "-i",
        str(source),
        "-vf",
        filter_chain,
        "-pix_fmt",
        "yuv420p",
        str(target),
    ]
    run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if run.returncode != 0:
        detail = (run.stderr or run.stdout or "").strip().splitlines()
        tail = detail[-1] if detail else "ffmpeg 执行失败"
        raise ValueError(f"视频裁剪失败：{tail}")
    if not target.exists():
        raise ValueError("视频裁剪失败，未生成输出文件。")
    return str(target)


def batch_process_images(
    action: str,
    input_paths: List[str],
    output_dir: str,
    *,
    key: str = "",
    block_size: int = 16,
    rounds: int = 3,
    text_payload: str = "",
    video_fps: int = 10,
    video_width: int = 480,
    video_start: float = 0.0,
    video_duration: float = 3.0,
    image_width: int = 1080,
    image_height: int = 1080,
    image_quality: int = 82,
    target_format: str = "jpg",
    gif_duration_ms: int = 120,
    audio_format: str = "mp3",
    progress_callback: Optional[Callable[[int, str, str, str], None]] = None,
) -> List[str]:
    """Batch-run a small set of existing local image actions.

    ``progress_callback`` (if provided) is invoked once per input file as
    ``callback(index, status, output, reason)`` where *status* is ``"ok"`` or
    ``"fail"``, *output* is the primary output path (or empty string) and
    *reason* is the failure reason (or empty string). The return value is
    unchanged (a list of successful output paths) so existing callers such as
    ``process_video_pipeline`` keep working without modification.
    """
    if not input_paths:
        raise ValueError("请先选择至少 1 个输入文件。")

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    saved: List[str] = []

    failed: List[str] = []

    for i, raw_path in enumerate(input_paths):
        src = Path(raw_path)
        if not src.exists():
            failed.append(f"{raw_path}（文件不存在）")
            if progress_callback:
                progress_callback(i, "fail", "", "文件不存在")
            continue

        try:
            item_outputs: List[str] = []
            if action == "encode":
                target = out_dir / f"{src.stem}_批量混淆.png"
                process_image("encode", str(src), str(target), key, block_size, rounds)
                item_outputs = [str(target)]
            elif action == "resize":
                target = out_dir / f"{src.stem}_统一尺寸{src.suffix.lower() or '.png'}"
                item_outputs = [resize_image(str(src), str(target), image_width, image_height)]
            elif action == "compress":
                target = out_dir / f"{src.stem}_压缩{src.suffix.lower() or '.jpg'}"
                item_outputs = [compress_image(str(src), str(target), quality=image_quality)]
            elif action == "convert":
                ext = f".{target_format.lower().lstrip('.')}"
                target = out_dir / f"{src.stem}_格式转换{ext}"
                item_outputs = [convert_image_format(str(src), str(target), target_format=target_format, quality=image_quality)]
            elif action == "watermark_text":
                target = out_dir / f"{src.stem}_文字水印{src.suffix.lower() or '.png'}"
                item_outputs = [add_text_watermark(str(src), str(target), text_payload, quality=image_quality)]
            elif action == "hide_text":
                target = out_dir / f"{src.stem}_批量藏字.png"
                hide_text_in_image(str(src), str(target), text_payload, key)
                item_outputs = [str(target)]
            elif action == "split_channels":
                prefix = str(out_dir / f"{src.stem}_批量通道")
                item_outputs = split_rgb_channels(str(src), prefix)
            elif action == "video_to_images":
                frame_dir = out_dir / f"{src.stem}_批量拆帧"
                item_outputs = extract_video_frames(
                    str(src),
                    str(frame_dir),
                    fps=video_fps,
                    start_sec=video_start,
                    duration_sec=video_duration,
                    width=video_width,
                    prefix=src.stem,
                )
            elif action == "video_to_gif":
                target = out_dir / f"{src.stem}_批量转GIF.gif"
                video_to_gif(
                    str(src),
                    str(target),
                    fps=video_fps,
                    start_sec=video_start,
                    duration_sec=video_duration,
                    width=video_width,
                )
                item_outputs = [str(target)]
            elif action == "gif_to_video":
                target = out_dir / f"{src.stem}_批量转视频.mp4"
                gif_to_video(str(src), str(target), fps=video_fps, width=video_width)
                item_outputs = [str(target)]
            elif action == "trim_video":
                target = out_dir / f"{src.stem}_批量裁剪.mp4"
                trim_video(
                    str(src),
                    str(target),
                    start_sec=video_start,
                    duration_sec=video_duration,
                    fps=video_fps,
                    width=video_width,
                )
                item_outputs = [str(target)]
            elif action == "batch_compress_video":
                target = out_dir / f"{src.stem}_批量视频压缩.mp4"
                item_outputs = [compress_video(str(src), str(target), fps=video_fps, width=video_width)]
            elif action == "batch_mute_video":
                target = out_dir / f"{src.stem}_批量静音.mp4"
                item_outputs = [mute_video(str(src), str(target), fps=video_fps, width=video_width)]
            elif action == "batch_extract_audio":
                target = out_dir / f"{src.stem}_批量提取音频.{audio_format}"
                item_outputs = [extract_audio(str(src), str(target), audio_format=audio_format)]
            elif action == "batch_gif_speed":
                target = out_dir / f"{src.stem}_批量GIF调速.gif"
                item_outputs = [change_gif_speed(str(src), str(target), duration_ms=gif_duration_ms, loop=0)]
            elif action == "batch_gif_compress":
                target = out_dir / f"{src.stem}_批量GIF压缩.gif"
                item_outputs = [compress_gif(str(src), str(target), width=video_width, duration_ms=gif_duration_ms, loop=0)]
            else:
                raise ValueError("当前批量处理暂不支持所选动作。")
            saved.extend(item_outputs)
            if progress_callback:
                progress_callback(i, "ok", item_outputs[0] if item_outputs else "", "")
        except Exception as exc:
            failed.append(f"{raw_path}（{exc}）")
            if progress_callback:
                progress_callback(i, "fail", "", str(exc))

    if failed:
        print(f"[批量处理] {len(failed)} 个文件处理失败：", file=sys.stderr)
        for item in failed:
            print(f"  - {item}", file=sys.stderr)

    return saved


def process_video_pipeline(
    input_path: str,
    output_dir: str,
    *,
    image_action: str,
    export_mode: str = "none",
    key: str = "",
    block_size: int = 16,
    rounds: int = 3,
    text_payload: str = "",
    video_fps: int = 10,
    video_width: int = 480,
    video_start: float = 0.0,
    video_duration: float = 3.0,
    image_width: int = 1080,
    image_height: int = 1080,
    image_quality: int = 82,
    target_format: str = "jpg",
) -> dict:
    """Extract frames from one video, then run an image batch action on the frames."""
    root_dir = Path(output_dir)
    root_dir.mkdir(parents=True, exist_ok=True)
    source = Path(input_path)
    if not source.exists():
        raise ValueError("视频文件不存在。")

    frames_dir = root_dir / "01_拆帧结果"
    processed_dir = root_dir / "02_处理结果"
    frames = extract_video_frames(
        input_path,
        str(frames_dir),
        fps=video_fps,
        start_sec=video_start,
        duration_sec=video_duration,
        width=video_width,
        prefix=source.stem,
    )
    # 对于不需要图片参数的动作（如 split_channels），传默认值即可不会被用到
    outputs = batch_process_images(
        image_action,
        frames,
        str(processed_dir),
        key=key,
        block_size=block_size,
        rounds=rounds,
        text_payload=text_payload,
        image_width=image_width,
        image_height=image_height,
        image_quality=image_quality,
        target_format=target_format,
    )
    final_output = None
    # split_channels 产出 3x 通道图不便回拼，跳过导出
    if image_action != "split_channels" and export_mode != "none":
        img_exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
        sources = [path for path in outputs if Path(path).suffix.lower() in img_exts]
        if export_mode == "gif" and len(sources) >= 2:
            final_output = str(root_dir / "03_导出结果.gif")
            create_gif_from_images(sources, final_output, duration_ms=max(int(1000 / max(video_fps, 1)), 20), loop=0)
        elif export_mode == "video" and len(sources) >= 2:
            final_output = str(root_dir / "03_导出结果.mp4")
            create_video_from_images(sources, final_output, fps=max(video_fps, 1), width=video_width)
    return {
        "frames_dir": str(frames_dir),
        "processed_dir": str(processed_dir),
        "frame_count": len(frames),
        "output_count": len(outputs),
        "outputs": outputs,
        "final_output": final_output,
    }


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
