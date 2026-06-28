from __future__ import annotations

import csv
import io
import logging
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..core.config import Settings
from ..core.errors import AppError

logger = logging.getLogger(__name__)


@dataclass
class ExtractedUnit:
    text: str
    modality: str = "text"
    metadata: dict[str, Any] = field(default_factory=dict)
    image_path: Path | None = None


@dataclass
class ExtractionResult:
    units: list[ExtractedUnit]
    page_count: int = 0


def _ocr_image(image_bytes: bytes, settings: Settings) -> str:
    try:
        import pytesseract
        from PIL import Image

        if settings.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        return pytesseract.image_to_string(image).strip()
    except Exception as exc:
        logger.warning("OCR unavailable or failed: %s", exc)
        return ""


def _parse_pdf(path: Path, derived_dir: Path, settings: Settings) -> ExtractionResult:
    try:
        import fitz
    except ImportError as exc:
        raise AppError("DEPENDENCY_MISSING", "PyMuPDF is required for PDF files.") from exc

    units: list[ExtractedUnit] = []
    document = fitz.open(path)
    image_index = 0
    for page_number, page in enumerate(document, start=1):
        text = page.get_text("text").strip()
        if len(text) < 40:
            pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            text = _ocr_image(pixmap.tobytes("png"), settings)
            modality = "ocr"
        else:
            modality = "text"
        if text:
            units.append(
                ExtractedUnit(
                    text=text,
                    modality=modality,
                    metadata={"page": page_number},
                )
            )

        for image in page.get_images(full=True):
            xref = image[0]
            raw = document.extract_image(xref)
            width, height = raw.get("width", 0), raw.get("height", 0)
            if width < 150 or height < 100:
                continue
            image_index += 1
            image_path = derived_dir / f"page-{page_number}-image-{image_index}.{raw['ext']}"
            image_path.write_bytes(raw["image"])
            ocr_text = _ocr_image(raw["image"], settings)
            units.append(
                ExtractedUnit(
                    text=ocr_text,
                    modality="image",
                    metadata={
                        "page": page_number,
                        "image_index": image_index,
                        "width": width,
                        "height": height,
                    },
                    image_path=image_path,
                )
            )
    page_count = len(document)
    document.close()
    return ExtractionResult(units=units, page_count=page_count)


def _parse_docx(path: Path, derived_dir: Path, settings: Settings) -> ExtractionResult:
    try:
        from docx import Document
    except ImportError as exc:
        raise AppError("DEPENDENCY_MISSING", "python-docx is required for DOCX files.") from exc

    document = Document(path)
    units: list[ExtractedUnit] = []
    section = ""
    for paragraph_index, paragraph in enumerate(document.paragraphs, start=1):
        text = paragraph.text.strip()
        if not text:
            continue
        if paragraph.style and paragraph.style.name.startswith("Heading"):
            section = text
        units.append(
            ExtractedUnit(
                text=text,
                metadata={"section": section, "paragraph": paragraph_index},
            )
        )
    for table_index, table in enumerate(document.tables, start=1):
        rows = [" | ".join(cell.text.strip() for cell in row.cells) for row in table.rows]
        units.append(
            ExtractedUnit(
                text="\n".join(rows),
                modality="table",
                metadata={"table": table_index, "section": section},
            )
        )
    try:
        with zipfile.ZipFile(path) as archive:
            media = sorted(name for name in archive.namelist() if name.startswith("word/media/"))
            for index, name in enumerate(media, start=1):
                raw = archive.read(name)
                extension = Path(name).suffix.lower() or ".bin"
                image_path = derived_dir / f"docx-image-{index}{extension}"
                image_path.write_bytes(raw)
                units.append(
                    ExtractedUnit(
                        text=_ocr_image(raw, settings),
                        modality="image",
                        metadata={"image_index": index, "section": section},
                        image_path=image_path,
                    )
                )
    except zipfile.BadZipFile:
        pass
    return ExtractionResult(units=units, page_count=0)


def _parse_xlsx(path: Path) -> ExtractionResult:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise AppError("DEPENDENCY_MISSING", "openpyxl is required for XLSX files.") from exc
    workbook = load_workbook(path, read_only=True, data_only=True)
    units: list[ExtractedUnit] = []
    for sheet in workbook.worksheets:
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            continue
        headers = [str(value or f"column_{index + 1}") for index, value in enumerate(rows[0])]
        for start in range(1, len(rows), 25):
            group = rows[start : start + 25]
            lines = [
                " | ".join(
                    f"{header}: {value}"
                    for header, value in zip(headers, row, strict=False)
                )
                for row in group
            ]
            units.append(
                ExtractedUnit(
                    text="\n".join(lines),
                    modality="table",
                    metadata={
                        "sheet": sheet.title,
                        "row_start": start + 1,
                        "row_end": start + len(group),
                    },
                )
            )
    workbook.close()
    return ExtractionResult(units=units)


def _parse_csv(path: Path) -> ExtractionResult:
    units: list[ExtractedUnit] = []
    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
    for start in range(0, len(rows), 25):
        group = rows[start : start + 25]
        lines = [" | ".join(f"{key}: {value}" for key, value in row.items()) for row in group]
        units.append(
            ExtractedUnit(
                text="\n".join(lines),
                modality="table",
                metadata={"row_start": start + 2, "row_end": start + len(group) + 1},
            )
        )
    return ExtractionResult(units=units)


def extract_file(
    path: Path,
    mime_type: str,
    derived_dir: Path,
    settings: Settings,
) -> ExtractionResult:
    derived_dir.mkdir(parents=True, exist_ok=True)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _parse_pdf(path, derived_dir, settings)
    if suffix == ".docx":
        return _parse_docx(path, derived_dir, settings)
    if suffix == ".xlsx":
        return _parse_xlsx(path)
    if suffix == ".csv":
        return _parse_csv(path)
    if suffix in {".png", ".jpg", ".jpeg"}:
        raw = path.read_bytes()
        return ExtractionResult(
            units=[
                ExtractedUnit(
                    text=_ocr_image(raw, settings),
                    modality="image",
                    metadata={"image_index": 1},
                    image_path=path,
                )
            ]
        )
    if suffix in {".txt", ".md"}:
        return ExtractionResult(
            units=[
                ExtractedUnit(
                    text=path.read_text(encoding="utf-8", errors="replace"),
                    modality="text",
                )
            ]
        )
    raise AppError("UNSUPPORTED_FILE", f"Cannot parse {mime_type}.")
