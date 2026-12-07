"""AI-B ingestion: PDFs are read by Docling, then split into "## Heading" sections (SS-I1)."""
import pytest

from scripts import ingest

PDF = ingest.KB_FOLDER / "claims_process_and_documents.pdf"


def test_sections_skip_the_title_and_table_rules():
    # The shape Docling gives back: the title as "##", a table with a "|---|" rule line.
    markdown = (
        "## Claims Process and Documents\n\nIntro line\n\n"
        "## Documents for a cashless claim\n\nNeeds an ID card.\n\n"
        "| Document | When |\n|----------|------|\n| ID card | Before the decision |\n"
    )
    sections = ingest.split_sections(markdown, "Claims Process and Documents")
    assert sections == [("Documents for a cashless claim",
                         "Needs an ID card. | Document | When | | ID card | Before the decision |")]


def test_docling_reads_the_claims_pdf():
    pytest.importorskip("docling")   # skipped on a laptop without Docling installed
    markdown = ingest.read_pdf(PDF)
    assert "## Documents for a cashless claim" in markdown
    assert "## Decision time" in markdown
    assert "| Discharge summary" in markdown            # the table survived as a table
    meta = ingest.read_metadata(PDF.with_suffix(".meta").read_text())
    assert meta["version"] == "2026.2" and meta["plan_id"] is None
