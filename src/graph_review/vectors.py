import os
from functools import lru_cache

from fastembed import TextEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from graph_review.code_parser import load_project


@lru_cache
def get_qdrant():
    url = os.environ.get("QDRANT_URL", "http://localhost:6333")
    if url.startswith("http"):
        return QdrantClient(url=url, api_key=os.environ.get("QDRANT_API_KEY"))
    if url == ":memory:":
        return QdrantClient(location=url)
    return QdrantClient(path=url)


def find_function_code():
    return [
        {"name": f.name, "file": f.file, "code": f.code}
        for f in load_project().functions.values()
    ]


def main():
    functions = find_function_code()
    model = TextEmbedding("BAAI/bge-small-en-v1.5")
    vectors = list(model.embed([f["code"] for f in functions], batch_size=16))
    save_functions(functions, vectors)
    get_qdrant().close()
    get_qdrant.cache_clear()


def save_functions(functions, vectors):
    client = get_qdrant()
    if client.collection_exists("code"):
        client.delete_collection("code")
    client.create_collection(
        "code", vectors_config=VectorParams(size=384, distance=Distance.COSINE)
    )
    client.upload_points(
        "code",
        points=[
            PointStruct(id=i, vector=v.tolist(), payload=f)
            for i, (f, v) in enumerate(zip(functions, vectors))
        ],
        wait=True,
    )
    print(f"Saved {len(functions)} functions to Qdrant")


if __name__ == "__main__":
    main()
