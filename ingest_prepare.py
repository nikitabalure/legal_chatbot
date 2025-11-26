# ingest_prepare.py
import os, json, re
from pathlib import Path
import pdfplumber
from docx import Document

OUT_META_DIR = Path("ingest_output")
OUT_META_DIR.mkdir(exist_ok=True)

def extract_pdf_with_layout(pdf_path: str):
    """
    Extract plain_text and layout_meta for each page using pdfplumber.
    layout_meta will contain per-word bbox, font-size if available.
    """
    all_text = []
    layout_meta = []
    with pdfplumber.open(pdf_path) as pdf:
        for pnum, page in enumerate(pdf.pages, start=1):
            page_words = page.extract_words(extra_attrs=["size", "fontname"])
            page_text = page.extract_text() or ""
            all_text.append(page_text)
            # Keep per-word small meta items for reconstruction if needed
            words_meta = []
            for w in page_words:
                words_meta.append({
                    "text": w.get("text"),
                    "x0": w.get("x0"),
                    "x1": w.get("x1"),
                    "top": w.get("top"),
                    "bottom": w.get("bottom"),
                    "size": w.get("size"),
                    "fontname": w.get("fontname"),
                })
            layout_meta.append({
                "page": pnum,
                "words": words_meta
            })
    plain_text = "\n\n".join(all_text)
    return plain_text, layout_meta

def extract_docx_simple(docx_path: str):
    """
    Extract paragraphs and a simple style meta: bold/italic/run-level info.
    """
    doc = Document(docx_path)
    paragraphs = []
    runs_meta = []  # for reconstruction
    for p_idx, para in enumerate(doc.paragraphs):
        text = para.text
        paragraphs.append(text)
        runs = []
        for run in para.runs:
            runs.append({
                "text": run.text,
                "bold": run.bold,
                "italic": run.italic,
                "underline": run.underline
            })
        runs_meta.append({
            "para_index": p_idx,
            "runs": runs
        })
    plain_text = "\n".join(paragraphs)
    return plain_text, runs_meta

def read_format_txt(format_path: str):
    """
    Format files are verbatim — keep them intact and store as text with a preserve flag.
    """
    with open(format_path, "r", encoding="utf8") as f:
        text = f.read()
    return text

if __name__ == "__main__":
    # Example usage: process the main PDF and the docx folder and formats folder
    # 1) PDF main
    pdf_plain, pdf_meta = extract_pdf_with_layout("docum.pdf")
    with open(OUT_META_DIR / "law_qa_plain.txt", "w", encoding="utf8") as f:
        f.write(pdf_plain)
    with open(OUT_META_DIR / "law_qa_layout.json", "w", encoding="utf8") as f:
        json.dump(pdf_meta, f)

    # 2) DOCX files
    DOCX_DIR = Path("templates_downloaded")
    for p in DOCX_DIR.glob("*.docx"):
        doc_plain, doc_meta = extract_docx_simple(str(p))
        slug = p.stem
        with open(OUT_META_DIR / f"{slug}_plain.txt", "w", encoding="utf8") as f:
            f.write(doc_plain)
        with open(OUT_META_DIR / f"{slug}_layout.json", "w", encoding="utf8") as f:
            json.dump(doc_meta, f)

    # 3) Format txt files (verbatim)
    FORMATS_DIR = Path("formats_extracted")
    for p in FORMATS_DIR.glob("*.txt"):
        txt = read_format_txt(p)
        slug = p.stem
        with open(OUT_META_DIR / f"{slug}_plain.txt", "w", encoding="utf8") as f:
            f.write(txt)
        # mark layout as "verbatim-preserve"
        with open(OUT_META_DIR / f"{slug}_layout.json", "w", encoding="utf8") as f:
            json.dump({"preserve_verbatim": True}, f)

    print("extraction done. check the folder:", OUT_META_DIR)
