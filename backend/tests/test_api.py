import app.api as api_module
import app.artifacts.generator as artifact_module
import app.ingestion.pipeline as pipeline_module
import app.main as main_module
import app.providers.llm as llm_module
import app.retrieval.vector_store as vector_module
import app.services as services_module
from app.core.config import Settings
from app.main import app
from app.retrieval.vector_store import get_vector_store
from fastapi.testclient import TestClient


def test_offline_vertical_slice(tmp_path, monkeypatch):
    settings = Settings(
        data_dir=tmp_path,
        database_path=tmp_path / "test.db",
        chroma_path=tmp_path / "chroma",
        use_hash_embeddings=True,
        openrouter_api_key="",
    )
    settings.ensure_directories()
    services_module.get_database.cache_clear()
    get_vector_store.cache_clear()
    monkeypatch.setattr(services_module, "get_settings", lambda: settings)
    monkeypatch.setattr(api_module, "get_settings", lambda: settings)
    monkeypatch.setattr(artifact_module, "get_settings", lambda: settings)
    monkeypatch.setattr(pipeline_module, "get_settings", lambda: settings)
    monkeypatch.setattr(main_module, "get_settings", lambda: settings)
    monkeypatch.setattr(llm_module, "get_settings", lambda: settings)
    monkeypatch.setattr(vector_module, "get_settings", lambda: settings)
    llm_module._llm = None

    with TestClient(app) as client:
        collection = client.post(
            "/api/v1/collections",
            json={"name": "Test collection", "description": "Offline slice"},
        )
        assert collection.status_code == 201
        collection_id = collection.json()["id"]

        upload = client.post(
            f"/api/v1/collections/{collection_id}/documents",
            files={
                "files": (
                    "facts.md",
                    b"# Facts\nThe project target is a 40 percent reduction.",
                    "text/markdown",
                )
            },
        )
        assert upload.status_code == 202
        document = upload.json()["items"][0]["document"]
        details = client.get(f"/api/v1/documents/{document['id']}")
        assert details.status_code == 200
        assert details.json()["status"] == "ready"
        assert details.json()["chunk_count"] == 1

        conversation = client.post(
            "/api/v1/conversations",
            json={"collection_id": collection_id, "title": "Test"},
        )
        assert conversation.status_code == 201
        conversation_id = conversation.json()["id"]

        ask = client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={
                "content": "What is the reduction target?",
                "mode": "local",
                "document_ids": [document["id"]],
            },
        )
        assert ask.status_code == 202
        run_id = ask.json()["request_id"]
        run = client.get(f"/api/v1/requests/{run_id}")
        assert run.status_code == 200
        assert run.json()["status"] == "completed"

        messages = client.get(
            f"/api/v1/conversations/{conversation_id}/messages"
        ).json()["items"]
        assistant = next(item for item in messages if item["role"] == "assistant")
        assert assistant["citations"]
        assert assistant["citations"][0]["document_name"] == "facts.md"

        artifact = client.post(
            "/api/v1/artifacts",
            json={
                "conversation_id": conversation_id,
                "message_id": assistant["id"],
                "title": "Test brief",
                "format": "md",
                "instructions": "Keep it concise.",
            },
        )
        assert artifact.status_code == 201
        download = client.get(
            f"/api/v1/artifacts/{artifact.json()['id']}/versions/1/download"
        )
        assert download.status_code == 200
        assert b"Sources" in download.content
