-- AI-B knowledge base (owner: Hemant). Needs the pgvector extension.
-- Kept in its own file so the journey tables still load on a machine without pgvector.
-- The extension itself is created once by the postgres superuser:
--     psql -U postgres -d secureshield -c "CREATE EXTENSION IF NOT EXISTS vector;"

-- One row per approved document version. Metadata lives here once;
-- the search filters on it (audience = access control, version = right wording).
CREATE TABLE kb_documents (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    doc_type VARCHAR(20) NOT NULL CHECK (doc_type IN ('WORDING', 'GUIDE', 'PROCEDURE', 'POLICY')),
    product_line VARCHAR(10) NOT NULL DEFAULT 'HEALTH',
    plan_id VARCHAR(10) REFERENCES plans (id),   -- NULL = applies to every plan
    version VARCHAR(10) NOT NULL,
    effective_date DATE NOT NULL,
    superseded_on DATE,                          -- NULL = the current version
    audience VARCHAR(10) NOT NULL CHECK (audience IN ('CUSTOMER', 'STAFF')),
    source_file VARCHAR(200) NOT NULL,
    -- How the text was read: Markdown as is, or a PDF converted by Docling (scripts/ingest.py).
    extracted_with VARCHAR(10) NOT NULL DEFAULT 'markdown' CHECK (extracted_with IN ('markdown', 'docling')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (title, version)
);

-- One row per section of a document. "section" is the heading we show as the source.
-- embedding = 768 numbers from nomic-embed-text that capture the meaning of the text.
CREATE TABLE kb_chunks (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES kb_documents (id) ON DELETE CASCADE,
    section VARCHAR(200) NOT NULL,
    content TEXT NOT NULL,
    embedding vector(768) NOT NULL
);

-- HNSW index: finds the nearest vectors fast without comparing every row.
-- vector_cosine_ops: we compare meanings by cosine distance (the <=> operator).
CREATE INDEX ix_kb_chunks_embedding ON kb_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX ix_kb_documents_filter ON kb_documents (audience, doc_type, plan_id);
