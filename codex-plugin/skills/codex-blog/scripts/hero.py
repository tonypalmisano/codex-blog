#!/usr/bin/env python3
"""Generate or validate a generated 1200x630 editorial hero image."""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import struct
import sys
import tempfile
from pathlib import Path
from typing import Any


WIDTH = 1200
HEIGHT = 630
MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_METADATA_BYTES = 64 * 1024
REQUIRED_METADATA = ("file", "prompt", "alt_text", "caption", "description", "source")
GENERATED_SOURCES = {"codex", "gemini", "generated"}


class HeroError(RuntimeError):
    """Raised when hero generation or validation fails."""


def _atomic_bytes(path: Path, data: bytes) -> None:
    if path.exists() and path.is_symlink():
        raise HeroError(f"refusing symlink output: {path}")
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".hero.", suffix=".tmp")
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _dimensions(data: bytes) -> tuple[str, int, int]:
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
        width, height = struct.unpack(">II", data[16:24])
        return "image/png", width, height
    if data.startswith(b"\xff\xd8\xff"):
        position = 2
        while position + 9 < len(data):
            if data[position] != 0xFF:
                position += 1
                continue
            marker = data[position + 1]
            position += 2
            if marker in {0xD8, 0xD9}:
                continue
            if position + 2 > len(data):
                break
            length = struct.unpack(">H", data[position : position + 2])[0]
            if marker in range(0xC0, 0xC4) and position + 7 <= len(data):
                height, width = struct.unpack(">HH", data[position + 3 : position + 7])
                return "image/jpeg", width, height
            if length < 2:
                break
            position += length
    raise HeroError("hero must be a valid PNG or JPEG raster image")


def validate_hero(story_dir: str | Path) -> dict[str, Any]:
    """Validate generated provenance, metadata, MIME, size, and dimensions."""
    story = Path(story_dir)
    metadata_path = story / "hero.json"
    errors: list[str] = []
    try:
        if metadata_path.is_symlink():
            raise OSError("hero.json must not be a symlink")
        if metadata_path.stat().st_size > MAX_METADATA_BYTES:
            raise OSError("hero.json exceeds size limit")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"valid": False, "errors": [f"invalid hero.json: {exc}"]}
    for key in REQUIRED_METADATA:
        if not isinstance(metadata.get(key), str) or not metadata[key].strip():
            errors.append(f"missing hero metadata: {key}")
    if str(metadata.get("source", "")).lower() not in GENERATED_SOURCES:
        errors.append("hero source must be generated; stock imagery is not allowed")
    filename = str(metadata.get("file", ""))
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.(?:png|jpe?g)", filename, re.IGNORECASE):
        errors.append("hero filename contains unsafe characters or an unsupported extension")
    image_path = story / filename
    try:
        resolved = image_path.resolve(strict=True)
        if resolved.parent != story.resolve():
            errors.append("hero file must stay inside the story directory")
        elif image_path.is_symlink() or not image_path.is_file():
            errors.append("hero file must be a regular file")
        elif image_path.stat().st_size > MAX_IMAGE_BYTES:
            errors.append("hero file exceeds size limit")
        else:
            data = image_path.read_bytes()
            mime, width, height = _dimensions(data)
            if (width, height) != (WIDTH, HEIGHT):
                errors.append(f"hero dimensions must be {WIDTH}x{HEIGHT}, got {width}x{height}")
            metadata.update({"mime_type": mime, "width": width, "height": height})
    except (OSError, HeroError) as exc:
        errors.append(str(exc))
    return {"valid": not errors, "errors": errors, "metadata": metadata}


def generate_gemini(prompt: str, story_dir: str | Path) -> dict[str, Any]:
    """Generate a hero with Gemini; Codex-native images should be materialized first."""
    key = os.environ.get("GOOGLE_AI_API_KEY")
    if not key:
        raise HeroError("GOOGLE_AI_API_KEY is not configured")
    try:
        from google import genai  # type: ignore
        from PIL import Image  # type: ignore
    except ImportError as exc:
        raise HeroError("google-genai and Pillow are required for Gemini generation") from exc
    client = genai.Client(api_key=key)
    interaction = client.interactions.create(
        model=os.environ.get("CODEX_BLOG_GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image"),
        input=prompt,
        response_format={"type": "image", "mime_type": "image/png", "aspect_ratio": "16:9"},
    )
    output = getattr(interaction, "output_image", None)
    raw = getattr(output, "data", None)
    if not raw:
        raise HeroError("Gemini returned no image")
    data = base64.b64decode(raw) if isinstance(raw, str) else raw
    with Image.open(io.BytesIO(data)) as image:
        image = image.convert("RGB")
        target_ratio = WIDTH / HEIGHT
        ratio = image.width / image.height
        if ratio > target_ratio:
            crop_width = round(image.height * target_ratio)
            left = (image.width - crop_width) // 2
            image = image.crop((left, 0, left + crop_width, image.height))
        else:
            crop_height = round(image.width / target_ratio)
            top = (image.height - crop_height) // 2
            image = image.crop((0, top, image.width, top + crop_height))
        image = image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG", optimize=True)
    story = Path(story_dir)
    story.mkdir(parents=True, exist_ok=True)
    _atomic_bytes(story / "hero.png", buffer.getvalue())
    return {"file": "hero.png", "source": "gemini", "prompt": prompt}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    validate = subparsers.add_parser("validate")
    validate.add_argument("story_dir")
    generate = subparsers.add_parser("generate")
    generate.add_argument("story_dir")
    generate.add_argument("--prompt", required=True)
    args = parser.parse_args(argv)
    try:
        result = (
            validate_hero(args.story_dir)
            if args.command == "validate"
            else generate_gemini(args.prompt, args.story_dir)
        )
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result.get("valid", True) else 1
    except HeroError as exc:
        print(json.dumps({"error": str(exc), "valid": False}, sort_keys=True))
        return 2


if __name__ == "__main__":
    sys.exit(main())
