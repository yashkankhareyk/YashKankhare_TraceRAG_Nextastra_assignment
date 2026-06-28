from __future__ import annotations

import json
import logging

from ..core.config import get_settings
from ..db.database import new_id, utc_now
from ..providers.llm import get_llm
from ..retrieval.vector_store import get_vector_store
from ..services import get_database
from .chunker import chunk_units
from .parsers import extract_file

logger = logging.getLogger(__name__)


def process_document(document_id: str, job_id: str) -> None:
    db = get_database()
    settings = get_settings()
    document = db.execute("SELECT * FROM documents WHERE id=?", (document_id,), one=True)
    if not document:
        return
    path = settings.uploads_dir / document["stored_name"]
    derived = settings.derived_dir / document_id
    try:
        db.update_job(job_id, stage="extracting", progress=15)
        with db.connect() as conn:
            conn.execute(
                "UPDATE documents SET status='processing',error=NULL WHERE id=?",
                (document_id,),
            )

        result = extract_file(path, document["mime_type"], derived, settings)
        db.update_job(job_id, stage="vision", progress=42)
        for unit in result.units:
            if unit.modality == "image" and unit.image_path:
                description = get_llm().describe_image(unit.image_path, unit.text)
                if description:
                    if unit.text:
                        unit.text = (
                            f"Visual description: {description}\nOCR text: {unit.text}"
                        )
                    else:
                        unit.text = f"Visual description: {description}"
        db.update_job(job_id, stage="chunking", progress=55)
        drafts = chunk_units(result.units)
        records = []
        with db.connect() as conn:
            conn.execute("DELETE FROM chunks WHERE document_id=?", (document_id,))
            for draft in drafts:
                chunk_id = new_id("chk")
                metadata = {
                    **draft.metadata,
                    "collection_id": document["collection_id"],
                    "document_id": document_id,
                    "document_name": document["display_name"],
                    "modality": draft.modality,
                }
                conn.execute(
                    """INSERT INTO chunks(id,document_id,modality,text,token_count,
                    metadata_json,created_at) VALUES(?,?,?,?,?,?,?)""",
                    (
                        chunk_id,
                        document_id,
                        draft.modality,
                        draft.text,
                        draft.token_count,
                        json.dumps(metadata),
                        utc_now(),
                    ),
                )
                records.append({"id": chunk_id, "text": draft.text, "metadata": metadata})

        db.update_job(job_id, stage="embedding", progress=75)
        get_vector_store().upsert(records)
        with db.connect() as conn:
            conn.execute(
                "UPDATE documents SET status='ready',page_count=?,error=NULL WHERE id=?",
                (result.page_count, document_id),
            )
        db.update_job(job_id, stage="ready", progress=100, status="completed")
    except Exception as exc:
        logger.exception(
            "Document ingestion failed",
            extra={"document_id": document_id, "job_id": job_id},
        )
        with db.connect() as conn:
            conn.execute(
                "UPDATE documents SET status='failed',error=? WHERE id=?",
                (str(exc), document_id),
            )
        db.update_job(job_id, stage="failed", progress=100, status="failed", error=str(exc))
