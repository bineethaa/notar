"""Image metadata via macOS `sips` — reads the file directly, not the
Spotlight index, so freshly downloaded files work immediately.

Heuristics separate camera photos (EXIF camera present), screenshots
and wallpapers (screen-sized, no camera EXIF) without any AI vision.
"""

from __future__ import annotations

import re
import subprocess
from functools import lru_cache
from pathlib import Path

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".heic", ".gif", ".webp", ".tiff", ".avif"}

# Common screen aspect ratios (w/h) for wallpaper detection
SCREEN_RATIOS = (16 / 9, 16 / 10, 3 / 2, 4 / 3, 21 / 9, 32 / 9, 1.0)
RATIO_TOLERANCE = 0.05
MIN_WALLPAPER_WIDTH = 1000

_SIPS_PROPS = ("pixelWidth", "pixelHeight", "make", "model", "creation")

_DATE_RE = re.compile(r"(\d{4})\D(\d{2})")


@lru_cache(maxsize=1024)
def image_meta(path_str: str) -> dict:
    meta = {"width": 0, "height": 0, "camera": None, "date": None}
    path = Path(path_str)
    if path.suffix.lower() not in IMAGE_SUFFIXES or not path.is_file():
        return meta
    try:
        cmd = ["sips"]
        for prop in _SIPS_PROPS:
            cmd += ["-g", prop]
        proc = subprocess.run(
            cmd + [str(path)], capture_output=True, text=True, timeout=15, check=False
        )
        values: dict[str, str] = {}
        for line in proc.stdout.splitlines():
            if ":" in line:
                key, _, value = line.partition(":")
                values[key.strip().lower()] = value.strip()

        def clean(value: str | None) -> str | None:
            if value is None:
                return None
            value = value.strip()
            return None if value in {"", "<nil>", "(null)"} else value

        meta["width"] = int(float(values.get("pixelwidth", "0") or 0))
        meta["height"] = int(float(values.get("pixelheight", "0") or 0))
        make = clean(values.get("make"))
        model = clean(values.get("model"))
        if make or model:
            meta["camera"] = " ".join(x for x in (make, model) if x)
        meta["date"] = clean(values.get("creation"))
    except (ValueError, subprocess.TimeoutExpired):
        pass
    return meta


def parse_year_month(date_str: str | None) -> tuple[str, str] | None:
    """Extract (YYYY, MM) from any date-ish string; None if absent."""
    if not date_str:
        return None
    match = _DATE_RE.search(date_str)
    if match:
        return match.group(1), match.group(2)
    return None


def is_screen_ratio(width: int, height: int) -> bool:
    if not width or not height or width < MIN_WALLPAPER_WIDTH:
        return False
    ratio = width / height
    return any(abs(ratio - target) <= RATIO_TOLERANCE for target in SCREEN_RATIOS)


def classify_image(path: Path) -> tuple[str, str] | None:
    """Return (signal_name, detail) for an image, or None if undecidable."""
    meta = image_meta(str(path))
    if meta["camera"]:
        return ("photo", f"EXIF camera: {meta['camera']}")
    if meta["width"] and is_screen_ratio(meta["width"], meta["height"]):
        return ("wallpaper", f"screen-sized {meta['width']}x{meta['height']}, no camera EXIF")
    return None
