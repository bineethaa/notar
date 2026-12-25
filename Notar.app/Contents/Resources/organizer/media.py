"""Extract content locally. Incomplete reads never authorize automatic filing."""

import json
import subprocess
import sys
from pathlib import Path

from .extract import get_text

IMAGES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".heic",
    ".heif",
    ".tiff",
    ".tif",
    ".bmp",
    ".webp",
    ".gif",
}
MEDIA = IMAGES | {".pdf"}
DOCUMENTS = MEDIA | {".docx"}


def read(path, plain):
    ext = path.suffix.lower()
    if ext in MEDIA:
        tool = Path(sys.executable).parent / "ReadMedia"
        if not tool.exists():
            tool = Path(__file__).resolve().parents[1] / "ReadMedia"
        try:
            raw = subprocess.run(
                [str(tool), str(path)], capture_output=True, timeout=900, check=True
            ).stdout
            pages = json.loads(raw)
            text = "\n\n".join(p["text"] for p in pages)
            labels = sorted({label for p in pages for label in p["labels"]})
            weak = any(p["weak"] for p in pages)
            return text, labels, weak, len(pages)
        except (OSError, subprocess.SubprocessError, KeyError, ValueError):
            return "", [], True, 0
    if ext in plain:
        if path.stat().st_size > 64 * 1024 * 1024:
            return "", [], True, 0
        text = path.read_bytes().decode("utf-8-sig", errors="replace")
        return text, [], "\ufffd" in text or "\0" in text, 1
    text = get_text(path, 64 * 1024 * 1024)
    return text, [], ext == ".docx" and not text, 1
