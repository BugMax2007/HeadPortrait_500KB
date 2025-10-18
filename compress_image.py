#!/usr/bin/env python3
"""
Compress an image so that the output file is under a target size (default 500 KB).

Usage:
    python compress_image.py input.jpg [output.jpg] --target-kb 500
"""
from __future__ import annotations

import argparse
import io
import shutil
import sys
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image, ImageFilter, ImageOps

try:
    LANCZOS = Image.Resampling.LANCZOS  # Pillow >= 9.1
except AttributeError:  # pragma: no cover
    LANCZOS = Image.LANCZOS  # type: ignore[attr-defined]

# Pillow uses 1..95 for reasonable JPEG quality levels.
MAX_JPEG_QUALITY = 95


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compress an image so that it is under the specified size."
    )
    parser.add_argument("input_path", type=Path, help="Source image to compress.")
    parser.add_argument(
        "output_path",
        type=Path,
        nargs="?",
        help="Destination path. Defaults to '<stem>_compressed.jpg' next to the input.",
    )
    parser.add_argument(
        "--target-kb",
        type=int,
        default=500,
        help="Maximum allowed file size in kilobytes. Default: 500.",
    )
    parser.add_argument(
        "--min-quality",
        type=int,
        default=20,
        help="Lower bound for JPEG quality during binary search. Default: 20.",
    )
    parser.add_argument(
        "--scale-step",
        type=float,
        default=0.9,
        help="Factor applied to width/height if quality tweaks are not enough. Default: 0.9.",
    )
    parser.add_argument(
        "--min-scale",
        type=float,
        default=0.3,
        help="Smallest fraction of the original dimensions to consider. Default: 0.3.",
    )
    parser.add_argument(
        "--no-sharpen",
        dest="sharpen",
        action="store_false",
        help="Disable post-resize sharpening filter (enabled by default).",
    )
    parser.set_defaults(sharpen=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    try:
        result = compress_image_file(
            input_path=args.input_path,
            output_path=args.output_path,
            target_kb=args.target_kb,
            min_quality=args.min_quality,
            scale_step=args.scale_step,
            min_scale=args.min_scale,
            sharpen=args.sharpen,
        )
    except Exception as exc:  # pragma: no cover - CLI surface
        sys.exit(str(exc))

    if result["action"] == "noop":
        print("Image already under target size; nothing to do.")
        return

    if result["action"] == "copied":
        print(
            f"Image already under target ({_format_size(result['final_size'])}). "
            f"Copied original to {result['output_path']}"
        )
        return

    print(
        f"Compressed {result['input_path']} -> {result['output_path']}\n"
        f"  Final size: {_format_size(result['final_size'])} "
        f"(target {_format_size(result['target_bytes'])})\n"
        f"  Dimensions: {result['dimensions'][0]}x{result['dimensions'][1]}\n"
        f"  JPEG quality: {result['quality']}"
    )


def compress_image_file(
    *,
    input_path: Path | str,
    output_path: Path | str | None = None,
    target_kb: int = 500,
    min_quality: int = 20,
    scale_step: float = 0.9,
    min_scale: float = 0.3,
    sharpen: bool = True,
) -> dict:
    """Compress `input_path` and persist result to `output_path`.

    Returns a dictionary describing the outcome or raises an exception if the target
    cannot be satisfied.
    """
    source_path = Path(input_path)
    if not source_path.is_file():
        raise FileNotFoundError(f"Input file not found: {source_path}")

    target_bytes = target_kb * 1024
    output = (
        Path(output_path)
        if output_path is not None
        else source_path.with_name(f"{source_path.stem}_compressed.jpg")
    )

    original_size = source_path.stat().st_size

    with Image.open(source_path) as img:
        source_dimensions = img.size
        prepared_image = _prepare_for_jpeg(img).copy()

    if original_size <= target_bytes:
        if source_path == output:
            return {
                "action": "noop",
                "input_path": source_path,
                "output_path": output,
                "final_size": original_size,
                "dimensions": source_dimensions,
                "quality": None,
                "target_bytes": target_bytes,
                "original_size": original_size,
                "sharpen": sharpen,
            }
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, output)
        return {
            "action": "copied",
            "input_path": source_path,
            "output_path": output,
            "final_size": original_size,
            "dimensions": source_dimensions,
            "quality": None,
            "target_bytes": target_bytes,
            "original_size": original_size,
            "sharpen": sharpen,
        }

    compressed = compress_to_target(
        image=prepared_image,
        target_bytes=target_bytes,
        min_quality=min_quality,
        scale_step=scale_step,
        min_scale=min_scale,
        sharpen=sharpen,
    )

    if compressed is None:
        raise ValueError(
            "Unable to reach the target size. Try increasing --target-kb or lowering "
            "--min-quality/--min-scale."
        )

    data, quality_used, final_size, final_dimensions = compressed

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)

    return {
        "action": "compressed",
        "input_path": source_path,
        "output_path": output,
        "final_size": final_size,
        "dimensions": final_dimensions,
        "quality": quality_used,
        "target_bytes": target_bytes,
        "original_size": original_size,
        "sharpen": sharpen,
    }


def compress_to_target(
    image: Image.Image,
    *,
    target_bytes: int,
    min_quality: int,
    scale_step: float,
    min_scale: float,
    sharpen: bool,
) -> Optional[Tuple[bytes, int, int, Tuple[int, int]]]:
    """Try to reach `target_bytes` by tweaking quality and, if needed, scaling down."""
    if not (0 < min_quality <= MAX_JPEG_QUALITY):
        raise ValueError("min_quality must be between 1 and 95")

    scale = 1.0
    best_candidate: Optional[Tuple[bytes, int, int, Tuple[int, int]]] = None

    while scale >= min_scale:
        if scale < 1.0:
            new_dimensions = (
                max(1, int(image.width * scale)),
                max(1, int(image.height * scale)),
            )
            # LANCZOS gives best perceptual quality when downscaling photographs.
            scaled_image = image.resize(new_dimensions, LANCZOS)
            if sharpen:
                scaled_image = _apply_sharpen(scaled_image)
        else:
            new_dimensions = image.size
            scaled_image = image

        candidate = _binary_search_jpeg(
            scaled_image, target_bytes=target_bytes, min_quality=min_quality
        )

        if candidate is not None:
            best_candidate = (*candidate, new_dimensions)
            break

        scale *= scale_step

    return best_candidate


def _binary_search_jpeg(
    image: Image.Image, *, target_bytes: int, min_quality: int
) -> Optional[Tuple[bytes, int, int]]:
    """Return encoded JPEG data <= target bytes or None if impossible with quality range."""
    low = min_quality
    high = MAX_JPEG_QUALITY
    best: Optional[Tuple[bytes, int, int]] = None

    while low <= high:
        quality = (low + high) // 2
        encoded = _encode_jpeg(image, quality)
        size = len(encoded)

        if size <= target_bytes:
            best = (encoded, quality, size)
            low = quality + 1  # Aim for highest acceptable quality.
        else:
            high = quality - 1

    return best


def _encode_jpeg(image: Image.Image, quality: int) -> bytes:
    buffer = io.BytesIO()
    save_kwargs = {"quality": quality, "optimize": True, "progressive": True, "subsampling": 0}
    try:
        image.save(buffer, format="JPEG", **save_kwargs)
    except TypeError:
        save_kwargs.pop("subsampling", None)
        image.save(buffer, format="JPEG", **save_kwargs)
    return buffer.getvalue()


def _prepare_for_jpeg(image: Image.Image) -> Image.Image:
    """Convert the image to an RGB JPEG-safe mode, flattening alpha if needed."""
    image = ImageOps.exif_transpose(image)

    if image.mode in ("RGBA", "LA"):
        background = Image.new("RGB", image.size, (255, 255, 255))
        alpha = image.split()[-1]
        background.paste(image, mask=alpha)
        return background

    if image.mode == "P":
        return image.convert("RGB")

    if image.mode != "RGB":
        return image.convert("RGB")

    return image


def _format_size(num_bytes: int) -> str:
    return f"{num_bytes / 1024:.1f} KB"


def _apply_sharpen(image: Image.Image) -> Image.Image:
    """Boost local contrast slightly to counteract blur introduced by resizing."""
    return image.filter(ImageFilter.UnsharpMask(radius=1.5, percent=150, threshold=3))


if __name__ == "__main__":
    main()
