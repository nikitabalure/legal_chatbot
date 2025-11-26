# chunk_and_ingest.py (helper chunking part)
import re
from typing import List

def clean_text_for_embedding(text: str) -> str:
    # light normalization: remove repeated whitespace but keep sentence structure
    text = re.sub(r"-\s*\n", "", text)      # remove hyphenation
    text = re.sub(r"\s+\n", "\n", text)      # collapse extra spaces before newline
    text = re.sub(r"\n{2,}", "\n\n", text)   # keep paragraph breaks
    text = re.sub(r"[ \t]{2,}", " ", text)
    # do NOT remove original meaningful newlines for format files
    return text.strip()

def chunk_by_char(text: str, max_chars: int = 1000, overlap: int = 200) -> List[str]:
    """
    Simple char-based chunker with overlap (works for legal text). 

    """
    text = text.strip()
    if len(text) <= max_chars:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = start + max_chars
        chunk = text[start:end]
        chunks.append(chunk.strip())
        start = end - overlap
        if start < 0:
            start = 0
        if end >= len(text):
            break
    return chunks
