"""Turning a photograph or a PDF into text.

Deployed, this is Amazon Textract. Locally it is pdftotext for digital
PDFs and Tesseract for images, so the whole tool runs with no AWS account.
Both paths return the same thing: plain text and the name of the engine
that produced it, which the UI shows so a user knows what read the page.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from typing import Any


class OcrError(RuntimeError):
    pass


def _run(cmd: list[str], timeout: int = 60) -> str:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise OcrError(f"{cmd[0]} failed: {exc}") from exc
    if proc.returncode != 0 and not proc.stdout.strip():
        raise OcrError(f"{cmd[0]} failed: {proc.stderr.strip()[:300]}")
    return proc.stdout


def _looks_digital(text: str) -> bool:
    letters = sum(ch.isalpha() for ch in text)
    return letters >= 40


def text_from_pdf(path: str) -> tuple[str, str]:
    text = _run(["pdftotext", "-layout", path, "-"])
    if _looks_digital(text):
        return text, "pdftotext"
    # A scanned PDF: render the first pages and read them as images.
    if not shutil.which("pdftoppm"):
        return text, "pdftotext"
    with tempfile.TemporaryDirectory() as tmp:
        _run(["pdftoppm", "-r", "200", "-png", "-f", "1", "-l", "3", path, os.path.join(tmp, "p")])
        chunks = []
        for name in sorted(os.listdir(tmp)):
            chunks.append(_run(["tesseract", os.path.join(tmp, name), "stdout", "--psm", "3"]))
        return "\n".join(chunks), "tesseract"


def text_from_image(path: str) -> tuple[str, str]:
    if not shutil.which("tesseract"):
        raise OcrError("tesseract is not installed on this machine")
    return _run(["tesseract", path, "stdout", "--psm", "3"]), "tesseract"


def local_extract(path: str, filename: str) -> tuple[str, str]:
    lowered = filename.lower()
    if lowered.endswith(".pdf"):
        return text_from_pdf(path)
    if lowered.endswith((".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp")):
        return text_from_image(path)
    # Anything else is assumed to be text already.
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read(), "plain text"


def textract_extract(data: bytes) -> tuple[str, str]:
    """Amazon Textract. PDFs and images both go through DetectDocumentText."""
    import boto3

    client = boto3.client("textract")
    try:
        resp = client.detect_document_text(Document={"Bytes": data})
    except Exception as exc:  # noqa: BLE001 - surfaced to the caller
        raise OcrError(f"Textract: {exc}") from exc
    lines = [b["Text"] for b in resp.get("Blocks", []) if b.get("BlockType") == "LINE"]
    return "\n".join(lines), "textract"


def extract_text(path: str | None, filename: str, data: bytes | None = None) -> tuple[str, str]:
    """Text plus the engine that produced it. Textract when configured."""
    if os.environ.get("TAAZA_OCR", "").lower() == "textract" and data:
        return textract_extract(data)
    if path:
        return local_extract(path, filename)
    raise OcrError("no document to read")
