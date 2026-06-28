"""Download/cache local model artifacts declared in models/manifest.json."""

from __future__ import annotations

from fastembed import TextEmbedding


def main() -> None:
    model_id = "BAAI/bge-small-en-v1.5"
    print(f"Caching {model_id}...")
    model = TextEmbedding(model_name=model_id)
    vector = next(iter(model.embed(["TraceRAG model cache validation"])))
    print(f"READY  {model_id} generated a {len(vector)}-dimension embedding.")
    print("Gemma 4 31B is hosted by OpenRouter; no local weight file is required.")


if __name__ == "__main__":
    main()

