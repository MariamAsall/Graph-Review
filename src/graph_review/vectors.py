import ast
import os
from functools import lru_cache
from pathlib import Path

from fastembed import TextEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams


@lru_cache
def get_qdrant():
    url = os.environ.get("QDRANT_URL", "http://localhost:6333")
    if url.startswith("http"):
        return QdrantClient(url=url, api_key=os.environ.get("QDRANT_API_KEY"))
    return QdrantClient(path=url)


def find_function_code(folder):
    items = []
    for path in Path(folder).rglob("*.py"):
        source = path.read_text()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.FunctionDef):
                code = ast.get_source_segment(source, node)
                items.append({"name": node.name, "file": str(path), "code": code})
    return items


def main():
    functions = find_function_code("shop")

    model = TextEmbedding("BAAI/bge-small-en-v1.5")
    vectors = list(model.embed([f["code"] for f in functions]))

    client = get_qdrant()
    if client.collection_exists("code"):
        client.delete_collection("code")
    client.create_collection(
        "code", vectors_config=VectorParams(size=384, distance=Distance.COSINE)
    )
    client.upsert(
        "code",
        points=[
            PointStruct(id=i, vector=v.tolist(), payload=f)
            for i, (f, v) in enumerate(zip(functions, vectors))
        ],
    )
    print(f"Saved {len(functions)} functions to Qdrant")

    question = "calculate a price after a percentage discount"
    query = next(model.embed([question])).tolist()
    hits = client.query_points("code", query=query, limit=3).points
    for hit in hits:
        print(round(hit.score, 3), hit.payload["name"])
    client.close()
    get_qdrant.cache_clear()


if __name__ == "__main__":
    main()