from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
import sqlite3

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
COLLECTION = "legal_docs"

model = SentenceTransformer(MODEL_NAME)
qclient = QdrantClient(path="./qdrant_data")
conn = sqlite3.connect("ingest_meta.db")
cur = conn.cursor()

def retrieve_top(query: str, top_k: int = 5):
    qvec = model.encode(query, convert_to_numpy=True)
    hits = qclient.query_points(collection_name=COLLECTION, query=qvec, limit=top_k).points
    results = []
    for h in hits:
        payload = h.payload
        results.append({
            "id": h.id,
            "score": h.score,
            "doc_id": payload.get("doc_id"),
            "chunk_index": payload.get("chunk_index"),
            "text": payload.get("text"),
            "source_type": payload.get("source_type")
        })
    return results

if __name__ == "__main__":
    q = "How to draft notice for late possession from builder?"
    res = retrieve_top(q, top_k=5)
    for r in res:
        print(">>>", r["doc_id"], r["score"])
        print(r["text"][:700], "...\n")
