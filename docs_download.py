import re
import os
import requests
from pypdf import PdfReader

PDF_PATH = "/Users/prabhatkumar/Desktop/legal documents/docum.pdf"
OUT_DIR = "templates_downloaded"

os.makedirs(OUT_DIR, exist_ok=True)

# extract all hyperlinks from PDF
reader = PdfReader(PDF_PATH)
urls = set()

for page in reader.pages:
    annots = page.get("/Annots")
    if annots:
        for annot in annots:
            aobj = annot.get_object()
            if "/A" in aobj and "/URI" in aobj["/A"]:
                urls.add(aobj["/A"]["/URI"])

print(f"found {len(urls)} URLs")

for url in urls:
    # we only want doc / docx
    if url.lower().endswith(".doc") or url.lower().endswith(".docx"):
        file_name = url.split("/")[-1]
        out_path = os.path.join(OUT_DIR, file_name)
        print("downloading:", url)
        r = requests.get(url)

        if r.status_code == 200:
            with open(out_path, "wb") as f:
                f.write(r.content)
            print("saved:", out_path)
        else:
            print("FAILED:", url, r.status_code)

print("done.")
