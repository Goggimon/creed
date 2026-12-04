from __future__ import annotations

import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

from modules.file_intelligence import resolve_authorized_path

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".heic", ".bmp", ".tiff"}


def _parse_png_jpeg_dimensions(raw: bytes) -> tuple[Optional[int], Optional[int], str]:
    if raw.startswith(b"\x89PNG\r\n\x1a\n") and len(raw) >= 24:
        w, h = struct.unpack(">II", raw[16:24])
        return int(w), int(h), "PNG"
    if raw.startswith(b"\xff\xd8"):
        i = 2
        n = len(raw)
        while i + 9 < n:
            if raw[i] != 0xFF:
                break
            marker = raw[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", raw[i + 5 : i + 9])
                return int(w), int(h), "JPEG"
            seg_len = struct.unpack(">H", raw[i + 2 : i + 4])[0]
            if seg_len < 2:
                break
            i += 2 + seg_len
        return None, None, "JPEG"
    if raw.startswith(b"GIF87a") or raw.startswith(b"GIF89a"):
        w, h = struct.unpack("<HH", raw[6:10])
        return int(w), int(h), "GIF"
    return None, None, "UNKNOWN"


def inspect_image_metadata(
    path: str,
    allowed_roots: Optional[list[Path]] = None,
) -> dict[str, Any]:
    """Inspect local image dimensions, format, and size without external uploads."""
    target = resolve_authorized_path(path, allowed_roots=allowed_roots)
    if not target.exists() or not target.is_file():
        return {"status": "error", "note": f"Image not found: {target}"}
    if target.suffix.lower() not in IMAGE_EXTENSIONS:
        return {"status": "error", "note": f"Unsupported image extension '{target.suffix}'."}

    raw = target.read_bytes()
    w, h, fmt = _parse_png_jpeg_dimensions(raw)

    if (w is None or h is None) and sys.platform == "darwin" and shutil.which("sips"):
        try:
            proc = subprocess.run(
                ["sips", "-g", "pixelWidth", "-g", "pixelHeight", "-g", "format", str(target)],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if proc.returncode == 0:
                for ln in proc.stdout.splitlines():
                    if "pixelWidth:" in ln:
                        w = int(ln.split(":", 1)[1].strip())
                    elif "pixelHeight:" in ln:
                        h = int(ln.split(":", 1)[1].strip())
                    elif "format:" in ln:
                        fmt = ln.split(":", 1)[1].strip().upper()
        except Exception:
            pass

    return {
        "status": "ok",
        "path": str(target),
        "format": fmt,
        "width": w,
        "height": h,
        "size_bytes": len(raw),
    }


def img_inspect_metadata(path: str, allowed_roots: Optional[list[Path]] = None) -> str:
    try:
        info = inspect_image_metadata(path, allowed_roots=allowed_roots)
        if info["status"] != "ok":
            return f"Error: {info['note']}"
        dims = f"{info['width']}x{info['height']}" if info["width"] and info["height"] else "unknown"
        return (
            f"Image: {info['path']}\nFormat: {info['format']}\n"
            f"Dimensions: {dims}\nSize: {info['size_bytes']} bytes"
        )
    except Exception as exc:
        return f"Image inspection failed: {exc}"


def img_ocr_extract(path: str, allowed_roots: Optional[list[Path]] = None) -> str:
    """
    Extract text locally from an authorized image using macOS Vision (via /usr/bin/swift)
    or local tesseract if installed. Never uploads images to external services.
    """
    try:
        target = resolve_authorized_path(path, allowed_roots=allowed_roots)
        if not target.exists() or not target.is_file():
            return f"Error: image not found: {target}"
        if target.suffix.lower() not in IMAGE_EXTENSIONS:
            return f"Error: unsupported image format '{target.suffix}'."

        if shutil.which("tesseract"):
            proc = subprocess.run(
                ["tesseract", str(target), "stdout"],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if proc.returncode == 0:
                txt = (proc.stdout or "").strip()
                return f"Local OCR (tesseract) for {target.name}:\n{txt or '(no text detected)'}"

        if sys.platform == "darwin" and shutil.which("swift"):
            swift_code = (
                "import Foundation\nimport Vision\nimport AppKit\n"
                "let args = CommandLine.arguments\n"
                "guard args.count > 1, let img = NSImage(contentsOfFile: args[1]), "
                "let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { exit(2) }\n"
                "let req = VNRecognizeTextRequest()\n"
                "req.recognitionLevel = .accurate\n"
                "let handler = VNImageRequestHandler(cgImage: cg, options: [:])\n"
                "try handler.perform([req])\n"
                "let lines = (req.results ?? []).compactMap { $0.topCandidates(1).first?.string }\n"
                "print(lines.joined(separator: \"\\n\"))\n"
            )
            proc = subprocess.run(
                ["swift", "-e", swift_code, str(target)],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if proc.returncode == 0:
                txt = (proc.stdout or "").strip()
                return f"Local OCR (macOS Vision) for {target.name}:\n{txt or '(no text detected)'}"
            return (
                f"Local macOS Vision OCR unavailable in current environment ({(proc.stderr or '').strip()[:160]}). "
                "Image was NOT uploaded externally."
            )

        return "Local OCR engine not available (neither macOS Vision swift nor tesseract found). Image was NOT uploaded externally."
    except subprocess.TimeoutExpired:
        return "Local OCR timed out after 15s. Image was NOT uploaded externally."
    except Exception as exc:
        return f"Local OCR failed: {exc}"


def register_tools(registry) -> None:
    registry.register(
        name="img_inspect_metadata",
        description="Inspect format, dimensions, and byte size of a local image inside ~/Documents or ~/Downloads.",
        parameters={
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Authorized image file path"}},
            "required": ["path"],
        },
        handler=img_inspect_metadata,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
    registry.register(
        name="img_ocr_extract",
        description="Extract text locally from an authorized image using macOS Vision or tesseract (never uploads images).",
        parameters={
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Authorized image file path"}},
            "required": ["path"],
        },
        handler=img_ocr_extract,
        capabilities=["filesystem_read"],
        side_effect="read_only",
    )
