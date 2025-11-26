from pypdf import PdfReader
import re, os

PDF_PATH = "docum.pdf"
OUT_FORMATS = "formats_extracted"
os.makedirs(OUT_FORMATS, exist_ok=True)

reader = PdfReader(PDF_PATH)

format_blocks = []
normal_lines = []

current_block = ""
in_format = False

FORMAT_HEADER_REGEX = re.compile(r"^Format for .*", re.IGNORECASE)

for page in reader.pages:
    lines = page.extract_text().split("\n")

    for line in lines:
        # detect start of a format
        if FORMAT_HEADER_REGEX.match(line.strip()):
            # if we were in a previous format, save it
            if in_format and current_block.strip():
                format_blocks.append(current_block)
                current_block = ""

            in_format = True

        if in_format:
            current_block += line + "\n"
        else:
            normal_lines.append(line)

# flush last block
if in_format and current_block.strip():
    format_blocks.append(current_block)

# write to files
for idx, fb in enumerate(format_blocks, start=1):
    with open(os.path.join(OUT_FORMATS, f"format_{idx}.txt"), "w", encoding="utf8") as f:
        f.write(fb)

print("formats extracted:", len(format_blocks))
print("normal text lines (for embeddings):", len(normal_lines))
