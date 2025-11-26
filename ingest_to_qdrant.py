# ingest_to_qdrant.py
import os, json, sqlite3
from pathlib import Path
from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, Distance, PointStruct
from sentence_transformers import SentenceTransformer
from tqdm import tqdm
from uuid import uuid4

from ingest_prepare import OUT_META_DIR  # ensure same path
from chunck_and_ingest import clean_text_for_embedding, chunk_by_char

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
COLLECTION = "legal_docs"
META_DB = "ingest_meta.db"
MAX_CHARS = 1000
OVERLAP = 200

# Initialize model & qdrant
model = SentenceTransformer(MODEL_NAME)
# Use local on-disk storage
qclient = QdrantClient(path="./qdrant_data")

# create collection if not exists
collections = [c.name for c in qclient.get_collections().collections]
if COLLECTION not in collections:
    qclient.create_collection(
        collection_name=COLLECTION,
        vectors_config=VectorParams(size=model.get_sentence_embedding_dimension(), distance=Distance.COSINE)
    )

# set up sqlite metadata DB
conn = sqlite3.connect(META_DB)
cur = conn.cursor()
cur.execute("""
CREATE TABLE IF NOT EXISTS documents (
    doc_id TEXT PRIMARY KEY,
    title TEXT,
    source_type TEXT,
    original_path TEXT,
    layout_meta_path TEXT,
    preserve_verbatim INTEGER
)
""")
conn.commit()

# iterate files in OUT_META_DIR that end with _plain.txt
plain_files = list(Path(OUT_META_DIR).glob("*_plain.txt"))
print("Found plain files:", len(plain_files))

point_id = 0
for p in plain_files:
    doc_id = p.stem.replace("_plain", "")
    plain_path = p
    layout_path = Path(OUT_META_DIR) / f"{doc_id}_layout.json"
    
    with open(plain_path, "r", encoding="utf8") as f:
        text = f.read()
    layout_meta = {}
    preserve_verbatim = 0
    if layout_path.exists():
        with open(layout_path, "r", encoding="utf8") as f:
            layout_meta = json.load(f)

    # docx & pdf -> layout_meta is NOT dict with preserve flag
    # txt format templates -> layout_meta is { "preserve_verbatim": true }
    if isinstance(layout_meta, dict) and layout_meta.get("preserve_verbatim") == True:
        preserve_verbatim = 1


    # store doc level metadata
    # source type heuristic: if original came from docx or pdf we can embed that in doc_id or layout meta
    # for simplicity, detect by presence of runs (docx) vs page words (pdf) vs preserve_verbatim
    source_type = "unknown"
    if isinstance(layout_meta, list):
        # likely pdf's layout_meta is list (pages)
        source_type = "pdf"
    elif isinstance(layout_meta, dict) and layout_meta.get("preserve_verbatim"):
        source_type = "format"
    else:
        # docx runs produce list or dict too; fallback:
        source_type = "docx"

    cur.execute("INSERT OR REPLACE INTO documents (doc_id, title, source_type, original_path, layout_meta_path, preserve_verbatim) VALUES (?, ?, ?, ?, ?, ?)",
                (doc_id, doc_id, source_type, str(plain_path), str(layout_path), preserve_verbatim))
    conn.commit()

    # preprocess
    if preserve_verbatim:
        # keep verbatim as a single chunk for formats
        chunks = [text]
    else:
        cleaned = clean_text_for_embedding(text)
        chunks = chunk_by_char(cleaned, max_chars=MAX_CHARS, overlap=OVERLAP)

    # embed and upsert in batches
    points = []
    for i, chunk in enumerate(chunks):
        vec = model.encode(chunk, convert_to_numpy=True)
        payload = {
            "doc_id": doc_id,
            "chunk_index": i,
            "text": chunk,
            "source_type": source_type,
            "preserve_verbatim": preserve_verbatim
        }
        points.append(PointStruct(
            id=str(uuid4()),
            vector=vec.tolist(),
            payload=payload
        ))
        # periodically push
        if len(points) >= 64:
            qclient.upsert(collection_name=COLLECTION, points=points)
            points = []

    if points:
        qclient.upsert(collection_name=COLLECTION, points=points)

print("Ingestion complete. Metadata DB:", META_DB)
conn.close()
