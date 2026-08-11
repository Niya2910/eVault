FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=300 \
    PIP_RETRIES=10 \
    DOCLING_INFERENCE_COMPILE_TORCH_MODELS=false

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    libgomp1 \
    libglib2.0-0 \
    libgl1 \
    libxcb1 \
    libx11-6 \
    libxext6 \
    libxi6 \
    libsm6 \
    libice6 \
    libxrender1 \
    && rm -rf /var/lib/apt/lists/*

# Install CPU-only torch + torchvision first so Docling's dependency resolution
# does not pull the ~2.5 GB CUDA wheels, which are bandwidth-prohibitive for the
# build and not needed for CPU inference. torchvision is required by Docling's
# layout model (torchvision::nms).
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu

COPY services/ai-service/pyproject.toml .
COPY services/ai-service/app ./app
COPY shared ./shared

RUN pip install --no-cache-dir -e .

# Prime the HuggingFace cache with Docling's default PDF pipeline weights so the
# first live conversion never stalls on a runtime download.
RUN python - <<'PY'
from docling.document_converter import DocumentConverter


def tiny_pdf(text: str = "PETITIONER WANTS A HEARING, THE RESPONDENT OBJECTS") -> bytes:
    part1 = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    page_no, content_no, font_no = 3, 4, 5
    stream = f"BT /F1 18 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
    page = (
        f"{page_no} 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]"
        f"/Contents {content_no} 0 R/Resources<</Font<</F1 {font_no} 0 R>>>>>>endobj\n"
    ).encode()
    pages_obj = f"2 0 obj<</Type/Pages/Kids[{page_no} 0 R]/Count 1>>endobj\n".encode()
    font_obj = f"{font_no} 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n".encode()
    content_obj = (
        f"{content_no} 0 obj<</Length {len(stream)}>>stream\n{stream}\nendstream\nendobj\n".encode()
    )
    body = page + content_obj + pages_obj + font_obj
    offsets, acc = [], b""
    for chunk in (page, content_obj, pages_obj, font_obj):
        offsets.append(len(acc))
        acc += chunk
    xref = (
        b"xref\n0 6\n0000000000 65535 f \n"
        + b"".join(f"{off:010d} 00000 n \n".encode() for off in offsets)
    )
    data = part1 + body + xref
    return data + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n" + b"%d" % len(data) + b"\n%%EOF\n"


from pathlib import Path

path = Path("/tmp/docling-warmup.pdf")
path.write_bytes(tiny_pdf())
markdown = DocumentConverter().convert(str(path)).document.export_to_markdown()
assert markdown.strip(), "docling warm-up produced no markdown"
print("Docling pipeline warm-up OK")
PY

EXPOSE 8000

CMD ["python", "-m", "app.main"] 