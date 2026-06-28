from app.graph.workflow import route_query


def base_state(query: str, mode: str = "auto"):
    return {
        "run_id": "run_test",
        "conversation_id": "conv_test",
        "message_id": "msg_test",
        "collection_id": "col_test",
        "query": query,
        "mode": mode,
        "document_ids": [],
    }


def test_auto_routes_fresh_question_to_hybrid():
    state = route_query(base_state("What is the latest release?"))
    assert state["needs_local"] is True
    assert state["needs_web"] is True


def test_local_mode_never_searches_web():
    state = route_query(base_state("latest release", "local"))
    assert state["needs_local"] is True
    assert state["needs_web"] is False


def test_web_mode_skips_local_retrieval():
    state = route_query(base_state("release", "web"))
    assert state["needs_local"] is False
    assert state["needs_web"] is True

