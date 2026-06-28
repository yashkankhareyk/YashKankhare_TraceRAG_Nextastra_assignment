from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from ..core.config import get_settings
from ..core.errors import AppError
from ..db.database import new_id, utc_now
from ..providers.llm import get_llm
from ..services import get_database

MIME_TYPES = {
    "md": "text/markdown",
    "txt": "text/plain",
    "json": "application/json",
    "csv": "text/csv",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
}


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-").lower()
    return slug[:80] or "artifact"


def _sources_section(citations: list[dict[str, Any]]) -> str:
    lines = ["## Sources"]
    for item in citations:
        if item["source_type"] == "web":
            label = item.get("title") or item.get("url")
            lines.append(f"- [{item['id']}] {label}: {item.get('url')}")
        else:
            location = f", page {item['page']}" if item.get("page") else ""
            lines.append(
                f"- [{item['id']}] {item.get('document_name', 'Document')}{location}"
            )
    return "\n".join(lines)


def _draft_content(
    title: str,
    answer: str,
    instructions: str,
    citations: list[dict[str, Any]],
) -> str:
    if get_llm().configured and instructions:
        system = """Create a polished artifact from the supplied grounded answer.
Preserve all [E#] citations exactly. Do not invent facts or sources.
Return Markdown only, beginning with a level-one title."""
        user = (
            f"Title: {title}\nInstructions: {instructions}\n"
            f"Grounded answer:\n{answer}\n\nSources:\n{json.dumps(citations)}"
        )
        body = get_llm().chat(system, user)
    else:
        body = f"# {title}\n\n{answer}"
        if instructions:
            body += f"\n\n## Revision brief\n\n{instructions}"
    if "## Sources" not in body:
        body += "\n\n" + _sources_section(citations)
    return body.strip() + "\n"


def _plain_text(markdown: str) -> str:
    text = re.sub(r"```.*?```", "", markdown, flags=re.DOTALL)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", text)
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[*_`>]", "", text)
    return text.strip()


def _write_docx(path: Path, markdown: str) -> None:
    try:
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.shared import Inches, Pt
    except ImportError as exc:
        raise AppError("DEPENDENCY_MISSING", "python-docx is required.") from exc

    document = Document()
    section = document.sections[0]
    section.top_margin = section.bottom_margin = Inches(0.8)
    section.left_margin = section.right_margin = Inches(0.9)
    styles = document.styles
    styles["Normal"].font.name = "Arial"
    styles["Normal"].font.size = Pt(10.5)
    for raw in markdown.splitlines():
        line = raw.strip()
        if not line:
            document.add_paragraph()
        elif line.startswith("# "):
            paragraph = document.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
            run = paragraph.add_run(line[2:])
            run.bold = True
            run.font.name = "Arial"
            run.font.size = Pt(24)
        elif line.startswith("## "):
            document.add_heading(line[3:], level=1)
        elif line.startswith("### "):
            document.add_heading(line[4:], level=2)
        elif line.startswith("- "):
            document.add_paragraph(line[2:], style="List Bullet")
        else:
            document.add_paragraph(line)
    document.save(path)


def _write_pdf(path: Path, markdown: str) -> None:
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    except ImportError as exc:
        raise AppError("DEPENDENCY_MISSING", "reportlab is required.") from exc
    styles = getSampleStyleSheet()
    story = []
    for raw in markdown.splitlines():
        line = raw.strip()
        if not line:
            story.append(Spacer(1, 8))
        elif line.startswith("# "):
            story.append(Paragraph(line[2:], styles["Title"]))
        elif line.startswith("## "):
            story.append(Paragraph(line[3:], styles["Heading1"]))
        elif line.startswith("### "):
            story.append(Paragraph(line[4:], styles["Heading2"]))
        elif line.startswith("- "):
            story.append(Paragraph(f"• {line[2:]}", styles["BodyText"]))
        else:
            safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            story.append(Paragraph(safe, styles["BodyText"]))
    document = SimpleDocTemplate(
        str(path),
        pagesize=letter,
        leftMargin=0.8 * inch,
        rightMargin=0.8 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    document.build(story)


def write_artifact(path: Path, format_name: str, markdown: str) -> None:
    if format_name == "md":
        path.write_text(markdown, encoding="utf-8")
    elif format_name == "txt":
        path.write_text(_plain_text(markdown), encoding="utf-8")
    elif format_name == "json":
        path.write_text(
            json.dumps({"content": _plain_text(markdown)}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    elif format_name == "csv":
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["section", "content"])
            section = "Summary"
            for line in markdown.splitlines():
                if line.startswith("#"):
                    section = line.lstrip("# ").strip()
                elif line.strip():
                    writer.writerow([section, _plain_text(line)])
    elif format_name == "docx":
        _write_docx(path, markdown)
    elif format_name == "pdf":
        _write_pdf(path, markdown)
    else:
        raise AppError("UNSUPPORTED_FORMAT", f"Unsupported artifact format: {format_name}")


def create_artifact(
    *,
    conversation_id: str,
    message_id: str,
    title: str,
    format_name: str,
    instructions: str,
) -> dict[str, Any]:
    db = get_database()
    settings = get_settings()
    message = db.execute(
        "SELECT * FROM messages WHERE id=? AND conversation_id=?",
        (message_id, conversation_id),
        one=True,
    )
    if not message or message["role"] != "assistant":
        raise AppError("INVALID_MESSAGE", "Choose an assistant answer to generate a file.")
    citations = json.loads(message["citations_json"])
    artifact_id = new_id("art")
    version_id = new_id("ver")
    extension = format_name
    directory = (settings.artifacts_dir / artifact_id).resolve()
    if settings.artifacts_dir not in directory.parents:
        raise AppError("UNSAFE_PATH", "Invalid artifact path.")
    directory.mkdir(parents=True, exist_ok=False)
    path = directory / f"{_slug(title)}-v1.{extension}"
    markdown = _draft_content(title, message["content"], instructions, citations)
    write_artifact(path, format_name, markdown)
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    now = utc_now()
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO artifacts(id,conversation_id,title,format,created_at) VALUES(?,?,?,?,?)",
            (artifact_id, conversation_id, title, format_name, now),
        )
        conn.execute(
            """INSERT INTO artifact_versions(id,artifact_id,version,parent_id,prompt,path,
            checksum,model,sources_json,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (
                version_id,
                artifact_id,
                1,
                None,
                instructions,
                str(path),
                checksum,
                settings.llm_model,
                json.dumps(citations),
                now,
            ),
        )
    return {
        "id": artifact_id,
        "title": title,
        "format": format_name,
        "version": 1,
        "version_id": version_id,
        "checksum": checksum,
        "created_at": now,
    }


def refine_artifact(artifact_id: str, prompt: str) -> dict[str, Any]:
    db = get_database()
    settings = get_settings()
    artifact = db.execute("SELECT * FROM artifacts WHERE id=?", (artifact_id,), one=True)
    latest = db.execute(
        """SELECT * FROM artifact_versions WHERE artifact_id=?
        ORDER BY version DESC LIMIT 1""",
        (artifact_id,),
        one=True,
    )
    if not artifact or not latest:
        raise AppError("ARTIFACT_NOT_FOUND", "Artifact not found.", status_code=404)
    source_path = Path(latest["path"]).resolve()
    if settings.artifacts_dir not in source_path.parents:
        raise AppError("UNSAFE_PATH", "Invalid artifact path.")
    # Keep revision grounded in the previous content. Binary formats use a plain extraction.
    if artifact["format"] in {"md", "txt", "json", "csv"}:
        previous = source_path.read_text(encoding="utf-8", errors="replace")
    elif artifact["format"] == "docx":
        from docx import Document

        previous = "\n".join(p.text for p in Document(source_path).paragraphs)
    else:
        try:
            import fitz

            pdf = fitz.open(source_path)
            previous = "\n".join(page.get_text() for page in pdf)
            pdf.close()
        except Exception:
            previous = ""
    citations = json.loads(latest["sources_json"])
    markdown = _draft_content(artifact["title"], previous, prompt, citations)
    version = latest["version"] + 1
    version_id = new_id("ver")
    path = source_path.parent / f"{_slug(artifact['title'])}-v{version}.{artifact['format']}"
    write_artifact(path, artifact["format"], markdown)
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    now = utc_now()
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO artifact_versions(id,artifact_id,version,parent_id,prompt,path,
            checksum,model,sources_json,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (
                version_id,
                artifact_id,
                version,
                latest["id"],
                prompt,
                str(path),
                checksum,
                settings.llm_model,
                latest["sources_json"],
                now,
            ),
        )
    return {
        "id": artifact_id,
        "title": artifact["title"],
        "format": artifact["format"],
        "version": version,
        "version_id": version_id,
        "checksum": checksum,
        "created_at": now,
    }
