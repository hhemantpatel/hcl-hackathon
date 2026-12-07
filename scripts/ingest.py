"""Load the approved knowledge documents into pgvector, for AI-B (owner: Hemant).

Run from the app/ folder:  python -m scripts.ingest
Reads every docs/kb/*.md and *.pdf (PS SS-I1: Markdown AND PDF).
  - Markdown: the metadata is at the top between two "---" lines.
  - PDF: Docling turns the PDF into Markdown; the metadata is in a file next to it with the
    same name and ".meta" (e.g. claims_process_and_documents.meta), the same "key: value" lines.
Metadata = title, doc_type, plan_id, version, effective_date, superseded_on, audience.
Each "## Heading" starts one chunk; the heading is the "section" we show as the source.
Safe to run again: it deletes the old documents first and loads them fresh.
"""
import asyncio
from pathlib import Path

from backend.db import connect
from backend.llm import embed

KB_FOLDER = Path(__file__).resolve().parent.parent / "docs" / "kb"


def read_pdf(path):
    """PDF -> Markdown text, with Docling (IBM's open-source document converter).

    Why Docling and not a plain text reader like pypdf: Docling looks at the page LAYOUT.
    A heading comes back as "## Heading" (so the section split below works the same as for
    Markdown files), a table stays a table, and columns are read in the right order.
    A plain reader returns only the loose text of each page: no headings, table cells become
    a row of words, and the metadata block has to be typed into the page itself.
    Trade-off: Docling is a big install (PyTorch + a small layout model, downloaded on first
    use) and takes a few seconds per PDF. Fine here: ingestion runs offline, not per question.
    Imported inside the function: only PDFs need it, and loading it takes a few seconds.
    """
    from docling.document_converter import DocumentConverter
    return DocumentConverter().convert(path).document.export_to_markdown()


def read_metadata(text):
    # "key: value" lines -> dict. An empty value -> None (SQL NULL).
    metadata = {}
    for line in text.strip().splitlines():
        key, value = line.split(":", 1)
        metadata[key.strip()] = value.strip() or None
    return metadata


def parse_document(text):
    # Markdown file: split "--- metadata --- body" into a dict and the body text.
    parts = text.split("---", 2)          # ["", "metadata lines", "body"]
    return read_metadata(parts[1]), parts[2]


def is_table_rule(line):
    # The "|-----|-----|" line under a Markdown table header: layout only, no words.
    return line.strip().startswith("|") and set(line.strip()) <= set("|-: ")


def split_sections(body, title):
    # One chunk per "## Heading". Why by heading: a source like
    # "Waiting periods, version 2026.1" is only honest if the chunk IS that section.
    sections = []
    for block in body.split("## ")[1:]:
        heading, _, content = block.partition("\n")
        if heading.strip() == title:
            continue   # Docling marks the PDF's title as a heading too: it is not a section
        lines = [line for line in content.splitlines() if not is_table_rule(line)]
        sections.append((heading.strip(), " ".join(" ".join(lines).split())))  # tidy spaces
    return sections


async def main():
    files = sorted(KB_FOLDER.glob("*.md")) + sorted(KB_FOLDER.glob("*.pdf"))
    async with await connect() as conn:   # one transaction: all documents load, or none
        await conn.execute("DELETE FROM kb_documents")   # chunks go too (ON DELETE CASCADE)
        for path in files:
            if path.suffix == ".pdf":
                try:
                    body = read_pdf(path)
                except ImportError:
                    # A laptop without Docling still loads every Markdown document.
                    print(f"SKIPPED {path.name}: Docling is not installed (see README, AI-B setup)")
                    continue
                meta = read_metadata(path.with_suffix(".meta").read_text())
                extracted_with = "docling"
            else:
                meta, body = parse_document(path.read_text())
                extracted_with = "markdown"
            cur = await conn.execute(
                "INSERT INTO kb_documents (title, doc_type, plan_id, version, effective_date,"
                " superseded_on, audience, source_file, extracted_with)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                (meta["title"], meta["doc_type"], meta["plan_id"], meta["version"],
                 meta["effective_date"], meta["superseded_on"], meta["audience"], path.name,
                 extracted_with),
            )
            document_id = (await cur.fetchone())["id"]
            for section, content in split_sections(body, meta["title"]):
                # The title and heading go into the embedding too, so a question about
                # "Family Shield waiting period" finds the right document's section.
                vector = await embed(f"{meta['title']} - {section}: {content}", "document")
                await conn.execute(
                    "INSERT INTO kb_chunks (document_id, section, content, embedding)"
                    " VALUES (%s, %s, %s, %s::vector)",
                    (document_id, section, content, str(vector)),
                )
            print(f"loaded {path.name} with {extracted_with}: {meta['title']} {meta['version']}"
                  f" ({meta['audience']})")


if __name__ == "__main__":
    # SelectorEventLoop: psycopg's async mode cannot run on Windows' default (Proactor) loop.
    asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop)
