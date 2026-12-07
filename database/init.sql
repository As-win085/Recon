-- Enable vector search support for future RAG implementation.

CREATE EXTENSION IF NOT EXISTS vector;

-- Confirm database initialization.
SELECT 'Recon database initialized successfully' AS message;