from __future__ import annotations

import json
import re
import time
from typing import Any, TypedDict

from ..db.database import new_id, utc_now
from ..providers.llm import get_llm
from ..providers.web_search import get_web_search
from ..retrieval.vector_store import get_vector_store
from ..schemas import Citation
from ..services import get_database

FRESHNESS_TERMS = re.compile(
    r"\b(latest|today|current|currently|recent|news|price|schedule|version|release|2026)\b",
    re.IGNORECASE,
)


class WorkflowState(TypedDict, total=False):
    run_id: str
    conversation_id: str
    message_id: str
    collection_id: str
    query: str
    mode: str
    document_ids: list[str]
    needs_local: bool
    needs_web: bool
    evidence: list[dict[str, Any]]
    answer: str
    citations: list[dict[str, Any]]
    trace: dict[str, Any]


def route_query(state: WorkflowState) -> WorkflowState:
    mode = state["mode"]
    needs_web = mode in {"web", "hybrid"} or (
        mode == "auto" and bool(FRESHNESS_TERMS.search(state["query"]))
    )
    needs_local = mode in {"local", "hybrid", "auto"}
    return {
        **state,
        "needs_web": needs_web,
        "needs_local": needs_local,
        "evidence": [],
        "trace": {"route": {"local": needs_local, "web": needs_web}},
    }


def retrieve_local(state: WorkflowState) -> WorkflowState:
    started = time.perf_counter()
    evidence = list(state.get("evidence", []))
    if state.get("needs_local"):
        results = get_vector_store().query(
            state["query"],
            collection_id=state["collection_id"],
            document_ids=state.get("document_ids") or None,
            limit=8,
        )
        for item in results:
            evidence.append(
                {
                    "id": item["id"],
                    "source_type": "document",
                    "text": item["text"],
                    "score": item["score"],
                    "metadata": item["metadata"],
                }
            )
    trace = dict(state.get("trace", {}))
    trace["local_retrieval_ms"] = round((time.perf_counter() - started) * 1000, 2)
    trace["local_evidence_count"] = len(evidence)
    return {**state, "evidence": evidence, "trace": trace}


def retrieve_web(state: WorkflowState) -> WorkflowState:
    started = time.perf_counter()
    evidence = list(state.get("evidence", []))
    if state.get("needs_web"):
        for index, item in enumerate(get_web_search().search(state["query"], 5), start=1):
            evidence.append(
                {
                    "id": f"web_{index}_{abs(hash(item['url']))}",
                    "source_type": "web",
                    "text": f"{item['title']}\n{item['text']}",
                    "score": item["score"],
                    "metadata": {
                        "title": item["title"],
                        "url": item["url"],
                        "retrieved_at": item["retrieved_at"],
                    },
                }
            )
    trace = dict(state.get("trace", {}))
    trace["web_retrieval_ms"] = round((time.perf_counter() - started) * 1000, 2)
    trace["total_evidence_count"] = len(evidence)
    return {**state, "evidence": evidence[:12], "trace": trace}


def generate_answer(state: WorkflowState) -> WorkflowState:
    started = time.perf_counter()
    evidence = state.get("evidence", [])
    answer = get_llm().grounded_answer(state["query"], evidence[:8])
    referenced = {
        int(value)
        for value in re.findall(r"\[E(\d+)\]", answer)
        if 1 <= int(value) <= min(8, len(evidence))
    }
    if not referenced and evidence:
        referenced = set(range(1, min(3, len(evidence)) + 1))
        answer += "\n\nSources consulted: " + ", ".join(f"[E{i}]" for i in sorted(referenced))

    citations: list[dict[str, Any]] = []
    for number in sorted(referenced):
        item = evidence[number - 1]
        metadata = item["metadata"]
        if item["source_type"] == "document":
            location = (
                f"p. {metadata['page']}"
                if metadata.get("page")
                else metadata.get("sheet", "")
            )
            citations.append(
                Citation(
                    id=f"E{number}",
                    source_type="document",
                    label=f"{metadata.get('document_name', 'Document')} {location}".strip(),
                    excerpt=item["text"][:500],
                    document_id=metadata.get("document_id"),
                    document_name=metadata.get("document_name"),
                    page=metadata.get("page"),
                    sheet=metadata.get("sheet"),
                    rows=(
                        f"{metadata.get('row_start')}-{metadata.get('row_end')}"
                        if metadata.get("row_start")
                        else None
                    ),
                ).model_dump()
            )
        else:
            citations.append(
                Citation(
                    id=f"E{number}",
                    source_type="web",
                    label=metadata.get("title") or metadata.get("url"),
                    excerpt=item["text"][:500],
                    url=metadata.get("url"),
                    title=metadata.get("title"),
                    retrieved_at=metadata.get("retrieved_at"),
                ).model_dump()
            )
    trace = dict(state.get("trace", {}))
    trace["generation_ms"] = round((time.perf_counter() - started) * 1000, 2)
    trace["citation_count"] = len(citations)
    return {**state, "answer": answer, "citations": citations, "trace": trace}


def build_graph():
    try:
        from langgraph.graph import END, START, StateGraph

        builder = StateGraph(WorkflowState)
        builder.add_node("route", route_query)
        builder.add_node("retrieve_local", retrieve_local)
        builder.add_node("retrieve_web", retrieve_web)
        builder.add_node("generate", generate_answer)
        builder.add_edge(START, "route")
        builder.add_edge("route", "retrieve_local")
        builder.add_edge("retrieve_local", "retrieve_web")
        builder.add_edge("retrieve_web", "generate")
        builder.add_edge("generate", END)
        return builder.compile()
    except ImportError:
        return None


GRAPH = build_graph()


def invoke_graph(state: WorkflowState) -> WorkflowState:
    if GRAPH is not None:
        return GRAPH.invoke(state)
    state = route_query(state)
    state = retrieve_local(state)
    state = retrieve_web(state)
    return generate_answer(state)


def execute_run(run_id: str) -> None:
    db = get_database()
    run = db.execute(
        """SELECT r.*,m.content,m.query_mode,m.conversation_id,c.collection_id
        FROM request_runs r JOIN messages m ON m.id=r.message_id
        JOIN conversations c ON c.id=m.conversation_id WHERE r.id=?""",
        (run_id,),
        one=True,
    )
    if not run:
        return
    try:
        with db.connect() as conn:
            conn.execute(
                "UPDATE request_runs SET status='running',updated_at=? WHERE id=?",
                (utc_now(), run_id),
            )
        state = invoke_graph(
            {
                "run_id": run_id,
                "conversation_id": run["conversation_id"],
                "message_id": run["message_id"],
                "collection_id": run["collection_id"],
                "query": run["content"],
                "mode": run["query_mode"] or "auto",
                "document_ids": json.loads(run["trace_json"] or "{}").get("document_ids", []),
            }
        )
        assistant = db.create_message(
            run["conversation_id"],
            "assistant",
            state["answer"],
            citations=state["citations"],
        )
        with db.connect() as conn:
            conn.execute("DELETE FROM evidence WHERE run_id=?", (run_id,))
            for rank, item in enumerate(state.get("evidence", []), start=1):
                conn.execute(
                    """INSERT INTO evidence(id,run_id,source_type,source_ref,rank,score,
                    excerpt,metadata_json) VALUES(?,?,?,?,?,?,?,?)""",
                    (
                        new_id("ev"),
                        run_id,
                        item["source_type"],
                        item["id"],
                        rank,
                        item["score"],
                        item["text"][:2000],
                        json.dumps(item["metadata"]),
                    ),
                )
            trace = {**state["trace"], "assistant_message_id": assistant["id"]}
            conn.execute(
                """UPDATE request_runs SET status='completed',trace_json=?,updated_at=?
                WHERE id=?""",
                (json.dumps(trace), utc_now(), run_id),
            )
    except Exception as exc:
        with db.connect() as conn:
            conn.execute(
                """UPDATE request_runs SET status='failed',error=?,updated_at=? WHERE id=?""",
                (str(exc), utc_now(), run_id),
            )
