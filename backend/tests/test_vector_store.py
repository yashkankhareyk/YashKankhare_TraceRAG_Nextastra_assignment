from app.retrieval.vector_store import EmbeddingProvider


def test_hash_embedding_is_deterministic_and_normalized():
    first = EmbeddingProvider._hash_vector("retrieval augmented generation")
    second = EmbeddingProvider._hash_vector("retrieval augmented generation")
    assert first == second
    norm = sum(value * value for value in first) ** 0.5
    assert abs(norm - 1.0) < 1e-8


def test_hash_embedding_changes_with_text():
    assert EmbeddingProvider._hash_vector("alpha") != EmbeddingProvider._hash_vector("beta")

