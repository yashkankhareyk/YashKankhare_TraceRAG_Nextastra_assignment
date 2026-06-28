from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from .artifacts.generator import MIME_TYPES, create_artifact, refine_artifact
from .core.config import get_settings
from .core.errors import AppError
from .db.database import new_id, utc_now
from .graph.workflow import execute_run
from .ingestion.pipeline import process_document
from .ingestion.storage import save_upload
from .retrieval.vector_store import get_vector_store
from .schemas import (
    ArtifactCreate,
    ArtifactRefine,
    CollectionCreate,
    ConversationCreate,
    MessageCreate,
)
from .services import get_database

router = APIRouter()


@router.post("/collections", status_code=201)
def create_collection(payload: CollectionCreate):
    return get_database().create_collection(payload.name, payload.description)


@router.get("/collections")
def list_collections():
    db = get_database()
    rows = db.execute(
        """SELECT c.*, COUNT(d.id) AS document_count
        FROM collections c LEFT JOIN documents d ON d.collection_id=c.id
        GROUP BY c.id ORDER BY c.created_at DESC"""
    )
    return {"items": rows}


@router.post("/collections/{collection_id}/documents", status_code=202)
async def upload_documents(
    collection_id: str,
    background_tasks: BackgroundTasks,
    files: Annotated[list[UploadFile], File()],
):
    settings = get_settings()
    db = get_database()
    collection = db.execute(
        "SELECT id FROM collections WHERE id=?", (collection_id,), one=True
    )
    if not collection:
        raise HTTPException(status_code=404, detail="Collection not found")
    if len(files) > settings.max_files_per_batch:
        raise AppError(
            "TOO_MANY_FILES",
            f"Upload at most {settings.max_files_per_batch} files per batch.",
            status_code=413,
        )

    response_items = []
    total_size = 0
    for upload in files:
        document_id = new_id("doc")
        stored = await save_upload(upload, document_id, settings)
        total_size += stored.size
        if total_size > settings.max_batch_mb * 1024 * 1024:
            stored.path.unlink(missing_ok=True)
            raise AppError(
                "BATCH_TOO_LARGE",
                f"The total upload must be at most {settings.max_batch_mb} MB.",
                status_code=413,
            )
        duplicate = db.execute(
            "SELECT * FROM documents WHERE collection_id=? AND checksum=?",
            (collection_id, stored.checksum),
            one=True,
        )
        if duplicate:
            stored.path.unlink(missing_ok=True)
            response_items.append(
                {"document": duplicate, "job": None, "duplicate": True}
            )
            continue
        record = {
            "id": document_id,
            "collection_id": collection_id,
            "display_name": stored.display_name,
            "stored_name": stored.stored_name,
            "mime_type": stored.mime_type,
            "size": stored.size,
            "checksum": stored.checksum,
            "status": "queued",
            "page_count": 0,
            "parser_version": "1",
            "error": None,
            "created_at": utc_now(),
        }
        with db.connect() as conn:
            conn.execute(
                """INSERT INTO documents(id,collection_id,display_name,stored_name,mime_type,
                size,checksum,status,page_count,parser_version,error,created_at)
                VALUES(:id,:collection_id,:display_name,:stored_name,:mime_type,:size,:checksum,
                :status,:page_count,:parser_version,:error,:created_at)""",
                record,
            )
        job = db.create_job(document_id)
        background_tasks.add_task(process_document, document_id, job["id"])
        response_items.append({"document": record, "job": job, "duplicate": False})
    return {"items": response_items}


@router.get("/collections/{collection_id}/documents")
def list_documents(collection_id: str):
    rows = get_database().execute(
        "SELECT * FROM documents WHERE collection_id=? ORDER BY created_at DESC",
        (collection_id,),
    )
    return {"items": rows}


@router.get("/documents/{document_id}")
def get_document(document_id: str):
    db = get_database()
    document = db.execute("SELECT * FROM documents WHERE id=?", (document_id,), one=True)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    document["chunk_count"] = db.execute(
        "SELECT COUNT(*) AS count FROM chunks WHERE document_id=?",
        (document_id,),
        one=True,
    )["count"]
    return document


@router.get("/jobs/{job_id}")
def get_job(job_id: str):
    job = get_database().execute("SELECT * FROM jobs WHERE id=?", (job_id,), one=True)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/jobs/{job_id}/retry", status_code=202)
def retry_job(job_id: str, background_tasks: BackgroundTasks):
    db = get_database()
    job = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,), one=True)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    db.update_job(job_id, stage="queued", progress=0, status="queued", error=None)
    background_tasks.add_task(process_document, job["document_id"], job_id)
    return {"status": "queued", "job_id": job_id}


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: str):
    settings = get_settings()
    db = get_database()
    document = db.execute("SELECT * FROM documents WHERE id=?", (document_id,), one=True)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    upload_path = (settings.uploads_dir / document["stored_name"]).resolve()
    derived_path = (settings.derived_dir / document_id).resolve()
    if settings.uploads_dir in upload_path.parents:
        upload_path.unlink(missing_ok=True)
    if (
        derived_path.exists()
        and settings.derived_dir in derived_path.parents
        and derived_path != settings.derived_dir
    ):
        shutil.rmtree(derived_path)
    get_vector_store().delete_document(document_id)
    with db.connect() as conn:
        conn.execute("DELETE FROM documents WHERE id=?", (document_id,))
    return None


@router.post("/conversations", status_code=201)
def create_conversation(payload: ConversationCreate):
    db = get_database()
    collection = db.execute(
        "SELECT id FROM collections WHERE id=?", (payload.collection_id,), one=True
    )
    if not collection:
        raise HTTPException(status_code=404, detail="Collection not found")
    now = utc_now()
    record = {
        "id": new_id("conv"),
        "collection_id": payload.collection_id,
        "title": payload.title,
        "created_at": now,
        "updated_at": now,
    }
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO conversations(id,collection_id,title,created_at,updated_at)
            VALUES(:id,:collection_id,:title,:created_at,:updated_at)""",
            record,
        )
    return record


@router.get("/conversations/{conversation_id}/messages")
def list_messages(conversation_id: str):
    db = get_database()
    rows = db.execute(
        "SELECT * FROM messages WHERE conversation_id=? ORDER BY created_at",
        (conversation_id,),
    )
    for row in rows or []:
        row["citations"] = json.loads(row.pop("citations_json", "[]"))
    return {"items": rows}


@router.post("/conversations/{conversation_id}/messages", status_code=202)
def create_message(
    conversation_id: str,
    payload: MessageCreate,
    background_tasks: BackgroundTasks,
):
    db = get_database()
    conversation = db.execute(
        "SELECT * FROM conversations WHERE id=?", (conversation_id,), one=True
    )
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if payload.document_ids:
        placeholders = ",".join("?" for _ in payload.document_ids)
        rows = db.execute(
            f"""SELECT id FROM documents WHERE collection_id=? AND id IN ({placeholders})
            AND status='ready'""",
            (conversation["collection_id"], *payload.document_ids),
        )
        if len(rows or []) != len(set(payload.document_ids)):
            raise AppError(
                "DOCUMENT_NOT_READY",
                "One or more selected documents are missing or not ready.",
            )
    message = db.create_message(
        conversation_id, "user", payload.content, query_mode=payload.mode
    )
    now = utc_now()
    run = {
        "id": new_id("run"),
        "message_id": message["id"],
        "status": "queued",
        "graph_version": "1",
        "model": get_settings().llm_model,
        "trace_json": json.dumps({"document_ids": payload.document_ids}),
        "error": None,
        "created_at": now,
        "updated_at": now,
    }
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO request_runs(id,message_id,status,graph_version,model,trace_json,
            error,created_at,updated_at)
            VALUES(:id,:message_id,:status,:graph_version,:model,:trace_json,:error,
            :created_at,:updated_at)""",
            run,
        )
    background_tasks.add_task(execute_run, run["id"])
    return {"message": message, "request_id": run["id"], "status": "queued"}


@router.get("/requests/{run_id}")
def get_request(run_id: str):
    run = get_database().execute(
        "SELECT * FROM request_runs WHERE id=?", (run_id,), one=True
    )
    if not run:
        raise HTTPException(status_code=404, detail="Request not found")
    run["trace"] = json.loads(run.pop("trace_json", "{}"))
    return run


@router.get("/requests/{run_id}/evidence")
def get_request_evidence(run_id: str):
    rows = get_database().execute(
        "SELECT * FROM evidence WHERE run_id=? ORDER BY rank", (run_id,)
    )
    for row in rows or []:
        row["metadata"] = json.loads(row.pop("metadata_json", "{}"))
    return {"items": rows}


@router.get("/requests/{run_id}/events")
async def request_events(run_id: str):
    db = get_database()
    if not db.execute("SELECT id FROM request_runs WHERE id=?", (run_id,), one=True):
        raise HTTPException(status_code=404, detail="Request not found")

    async def event_stream():
        last_status = None
        for _ in range(180):
            run = db.execute(
                "SELECT * FROM request_runs WHERE id=?", (run_id,), one=True
            )
            if not run:
                yield 'event: error\ndata: {"message":"Request disappeared"}\n\n'
                return
            if run["status"] != last_status:
                yield f"event: status\ndata: {json.dumps({'status': run['status']})}\n\n"
                last_status = run["status"]
            if run["status"] == "completed":
                trace = json.loads(run["trace_json"] or "{}")
                assistant = db.execute(
                    "SELECT * FROM messages WHERE id=?",
                    (trace.get("assistant_message_id"),),
                    one=True,
                )
                payload = {
                    "message_id": assistant["id"],
                    "content": assistant["content"],
                    "citations": json.loads(assistant["citations_json"]),
                    "trace": trace,
                }
                yield f"event: answer\ndata: {json.dumps(payload)}\n\n"
                yield 'event: done\ndata: {"status":"completed"}\n\n'
                return
            if run["status"] == "failed":
                yield f"event: error\ndata: {json.dumps({'message': run['error']})}\n\n"
                return
            yield ": keep-alive\n\n"
            await asyncio.sleep(0.5)
        yield 'event: error\ndata: {"message":"Timed out waiting for the answer"}\n\n'

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/artifacts", status_code=201)
def generate_artifact(payload: ArtifactCreate):
    return create_artifact(
        conversation_id=payload.conversation_id,
        message_id=payload.message_id,
        title=payload.title,
        format_name=payload.format,
        instructions=payload.instructions,
    )


@router.post("/artifacts/{artifact_id}/versions", status_code=201)
def create_artifact_version(artifact_id: str, payload: ArtifactRefine):
    return refine_artifact(artifact_id, payload.prompt)


@router.get("/artifacts")
def list_artifacts(conversation_id: str):
    rows = get_database().execute(
        """SELECT a.*,MAX(v.version) AS latest_version
        FROM artifacts a JOIN artifact_versions v ON v.artifact_id=a.id
        WHERE a.conversation_id=? GROUP BY a.id ORDER BY a.created_at DESC""",
        (conversation_id,),
    )
    return {"items": rows}


@router.get("/artifacts/{artifact_id}/versions")
def list_artifact_versions(artifact_id: str):
    rows = get_database().execute(
        """SELECT id,artifact_id,version,parent_id,prompt,checksum,model,created_at
        FROM artifact_versions WHERE artifact_id=? ORDER BY version DESC""",
        (artifact_id,),
    )
    return {"items": rows}


@router.get("/artifacts/{artifact_id}/versions/{version}/download")
def download_artifact(artifact_id: str, version: int):
    db = get_database()
    settings = get_settings()
    row = db.execute(
        """SELECT a.title,a.format,v.path FROM artifacts a
        JOIN artifact_versions v ON v.artifact_id=a.id
        WHERE a.id=? AND v.version=?""",
        (artifact_id, version),
        one=True,
    )
    if not row:
        raise HTTPException(status_code=404, detail="Artifact version not found")
    path = Path(row["path"]).resolve()
    if settings.artifacts_dir not in path.parents or not path.is_file():
        raise AppError("UNSAFE_PATH", "Artifact file is unavailable.", status_code=404)
    filename = f"{row['title']}-v{version}.{row['format']}"
    return FileResponse(path, media_type=MIME_TYPES[row["format"]], filename=filename)
