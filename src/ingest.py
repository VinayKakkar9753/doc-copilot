"""Step 1: read every PDF, Word, Markdown and text file in data/docs and index it.

Each file is split into chunks of about 1,000 characters. Every chunk remembers
its file name and where it came from (page number for PDFs, heading for Word and
Markdown), so answers can cite "Staff-Handbook.md, Leave" or "Vehicle-Policy.pdf p.2".

Run:  python src/ingest.py            (rebuilds the index from data/docs)
      python src/ingest.py --folder "C:/path/to/other/docs"
"""
import argparse
import hashlib
import re
from pathlib import Path

from common import DOCS_DIR, EMBED_DIMENSIONS, SEARCH_INDEX, embed, index_client, search_client

SUPPORTED = {".pdf", ".docx", ".md", ".txt"}
CHUNK_CHARS = 1000
OVERLAP_CHARS = 150


# ---------- reading files into (location, text) sections ----------

def read_pdf(path):
    from pypdf import PdfReader

    for number, page in enumerate(PdfReader(str(path)).pages, start=1):
        yield f"p.{number}", page.extract_text() or ""


def read_docx(path):
    import docx

    heading, lines = "Start", []
    for para in docx.Document(str(path)).paragraphs:
        if para.style.name.lower().startswith("heading") and para.text.strip():
            if lines:
                yield heading, "\n".join(lines)
            heading, lines = para.text.strip(), []
        elif para.text.strip():
            lines.append(para.text.strip())
    if lines:
        yield heading, "\n".join(lines)


def read_markdown(path):
    heading, lines = "Start", []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^#{1,3}\s+(.*)", line)
        if match:
            if any(l.strip() for l in lines):
                yield heading, "\n".join(lines).strip()
            heading, lines = match.group(1).strip(), []
        else:
            lines.append(line)
    if any(l.strip() for l in lines):
        yield heading, "\n".join(lines).strip()


def read_file(path):
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return read_pdf(path)
    if suffix == ".docx":
        return read_docx(path)
    return read_markdown(path)


# ---------- chunking ----------

def split_text(text, size=CHUNK_CHARS, overlap=OVERLAP_CHARS):
    """Split on paragraph boundaries into chunks of about `size` characters."""
    text = re.sub(r"[ \t]+", " ", text).strip()
    if len(text) <= size:
        return [text] if text else []
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()]
    chunks, current = [], ""
    for para in paragraphs:
        if current and len(current) + len(para) + 1 > size:
            chunks.append(current)
            current = current[-overlap:] + " " + para  # carry a little context forward
        else:
            current = f"{current}\n{para}" if current else para
    if current:
        chunks.append(current)
    return chunks


def build_chunks(folder):
    chunks = []
    files = sorted(p for p in Path(folder).rglob("*") if p.suffix.lower() in SUPPORTED)
    for path in files:
        for location, text in read_file(path):
            for part, piece in enumerate(split_text(text)):
                uid = hashlib.md5(f"{path.name}|{location}|{part}".encode()).hexdigest()
                chunks.append({"id": uid, "source": path.name, "location": location,
                               "content": piece})
    return files, chunks


# ---------- index ----------

def create_index():
    from azure.search.documents.indexes.models import (
        HnswAlgorithmConfiguration, SearchableField, SearchField, SearchFieldDataType,
        SearchIndex, SimpleField, VectorSearch, VectorSearchProfile,
    )

    fields = [
        SimpleField(name="id", type=SearchFieldDataType.String, key=True),
        SearchableField(name="content", type=SearchFieldDataType.String),
        SimpleField(name="source", type=SearchFieldDataType.String, filterable=True,
                    facetable=True),
        SimpleField(name="location", type=SearchFieldDataType.String),
        SearchField(name="content_vector",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                    searchable=True, vector_search_dimensions=EMBED_DIMENSIONS,
                    vector_search_profile_name="default-profile"),
    ]
    vector_search = VectorSearch(
        algorithms=[HnswAlgorithmConfiguration(name="hnsw")],
        profiles=[VectorSearchProfile(name="default-profile", algorithm_configuration_name="hnsw")],
    )
    client = index_client()
    if SEARCH_INDEX in list(client.list_index_names()):
        client.delete_index(SEARCH_INDEX)  # full rebuild keeps removed files out of answers
    client.create_index(SearchIndex(name=SEARCH_INDEX, fields=fields, vector_search=vector_search))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", default=str(DOCS_DIR))
    args = parser.parse_args()

    files, chunks = build_chunks(args.folder)
    if not chunks:
        raise SystemExit(f"No readable .pdf, .docx, .md or .txt files found in {args.folder}")
    print(f"Read {len(files)} files -> {len(chunks)} chunks")

    create_index()
    vectors = embed([f"{c['source']} {c['location']}\n{c['content']}" for c in chunks])
    for chunk, vector in zip(chunks, vectors):
        chunk["content_vector"] = vector
    uploaded = 0
    client = search_client()
    for start in range(0, len(chunks), 500):
        uploaded += sum(r.succeeded for r in client.upload_documents(chunks[start:start + 500]))
    print(f"Index '{SEARCH_INDEX}' ready: {uploaded}/{len(chunks)} chunks uploaded")
    for f in files:
        print(f"  - {f.name}")


if __name__ == "__main__":
    main()
