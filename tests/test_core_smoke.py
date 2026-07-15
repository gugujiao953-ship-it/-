from __future__ import annotations

from pathlib import Path

from PIL import Image

from confuse_image import (
    compress_image,
    create_gif_from_images,
    extract_text_from_image,
    hide_text_in_image,
    process_image,
)


def _sample_image(path: Path, color: tuple[int, int, int]) -> None:
    image = Image.new("RGB", (32, 32), color)
    image.save(path)


def test_confuse_round_trip(tmp_path: Path) -> None:
    source = tmp_path / "source.png"
    encoded = tmp_path / "encoded.png"
    restored = tmp_path / "restored.png"
    _sample_image(source, (20, 120, 220))

    process_image("encode", str(source), str(encoded), "demo-key", 8, 2)
    process_image("decode", str(encoded), str(restored), "demo-key", 8, 2)

    assert restored.exists()
    assert Image.open(restored).size == (32, 32)


def test_text_steganography_round_trip(tmp_path: Path) -> None:
    source = tmp_path / "source.png"
    hidden = tmp_path / "hidden.png"
    _sample_image(source, (180, 90, 40))

    hide_text_in_image(str(source), str(hidden), "hello 影图", "key")

    assert extract_text_from_image(str(hidden), "key") == "hello 影图"


def test_create_gif_from_images(tmp_path: Path) -> None:
    first = tmp_path / "a.png"
    second = tmp_path / "b.png"
    output = tmp_path / "out.gif"
    _sample_image(first, (255, 0, 0))
    _sample_image(second, (0, 0, 255))

    create_gif_from_images([str(first), str(second)], str(output), duration_ms=80)

    assert output.exists()
    assert Image.open(output).is_animated


def test_compress_image(tmp_path: Path) -> None:
    source = tmp_path / "source.png"
    output = tmp_path / "compressed.jpg"
    _sample_image(source, (40, 200, 100))

    compress_image(str(source), str(output), quality=80)

    assert output.exists()
    assert Image.open(output).format == "JPEG"
