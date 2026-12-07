"""Load the approved knowledge documents into pgvector, for AI-B (owner: Hemant).

Run from the app/ folder:  python -m scripts.ingest
Reads every docs/kb/*.md and *.pdf. Each file starts with its metadata between two
"---" lines (title, doc_type, plan_id, version, effective_date, superseded_on, audience).
Each "## Heading" starts one chunk; the heading is the "section" we show as the source.
Safe to run again: it deletes the old documents first and loads them fresh.
"""
import asyncio
from pathlib import Path

from pypdf import PdfReader

from backend.db import connect
from backend.llm import embed

KB_FOLDER = Path(__file__).resolve().parent.parent / "docs" / "kb"


def read_text(path):
    if path.suffix == ".pdf":
        # PS SS-I1: Markdown AND PDF. pypdf gives us the text of each page.
        return "\n".join(page.extract_text() for page in PdfReader(path).pages)
    return path.read_text()


def parse_document(text):
    # Split "--- metadata --- body" into a dict and the body text.
    parts = text.split("---", 2)          # ["", "metadata lines", "body"]
    metadata = {}
    for line in parts[1].strip().splitlines():
        key, value = line.split(":", 1)
        metadata[key.strip()] = value.strip() or None   # empty value -> None (SQL NULL)
    return metadata, parts[2]


def split_sections(body):
    # One chunk per "## Heading". Why by heading: a source like
    # "Waiting periods, version 2026.1" is only honest if the chunk IS that section.
    sections = []
    for block in body.split("## ")[1:]:
        heading, _, content = block.partition("\n")
        sections.append((heading.strip(), " ".join(content.split())))  # tidy spaces
    return sections


async def main():
    files = sorted(KB_FOLDER.glob("*.md")) + sorted(KB_FOLDER.glob("*.pdf"))
    async with await connect() as conn:   # one transaction: all documents load, or none
        await conn.execute("DELETE FROM kb_documents")   # chunks go too (ON DELETE CASCADE)
        for path in files:
            meta, body = parse_document(read_text(path))
            cur = await conn.execute(
                "INSERT INTO kb_documents (title, doc_type, plan_id, version, effective_date,"
                " superseded_on, audience, source_file) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
                " RETURNING id",
                (meta["title"], meta["doc_type"], meta["plan_id"], meta["version"],
                 meta["effective_date"], meta["superseded_on"], meta["audience"], path.name),
            )
            document_id = (await cur.fetchone())["id"]
            for section, content in split_sections(body):
                # The title and heading go into the embedding too, so a question about
                # "Family Shield waiting period" finds the right document's section.
                vector = await embed(f"{meta['title']} - {section}: {content}", "document")
                await conn.execute(
                    "INSERT INTO kb_chunks (document_id, section, content, embedding)"
                    " VALUES (%s, %s, %s, %s::vector)",
                    (document_id, section, content, str(vector)),
                )
            print(f"loaded {path.name}: {meta['title']} {meta['version']} ({meta['audience']})")


if __name__ == "__main__":
    # SelectorEventLoop: psycopg's async mode cannot run on Windows' default (Proactor) loop.
    asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop)
