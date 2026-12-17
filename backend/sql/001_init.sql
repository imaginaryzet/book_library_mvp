CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE IF NOT EXISTS users (
    id BIGSERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL,
    password_hash TEXT NOT NULL,
    role VARCHAR(16) NOT NULL CHECK (role IN ('guest', 'user', 'admin')) DEFAULT 'user',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS books (
    id BIGSERIAL PRIMARY KEY,
    title VARCHAR(300) NOT NULL,
    normalized_title VARCHAR(300) NOT NULL,
    author VARCHAR(200) NOT NULL,
    genre VARCHAR(100) NOT NULL DEFAULT 'Без жанра',
    isbn VARCHAR(32),
    normalized_isbn VARCHAR(32),
    year INTEGER CHECK (year IS NULL OR (year >= 1000 AND year <= 2100)),
    description TEXT,
    status VARCHAR(16) NOT NULL CHECK (status IN ('active', 'deleted')) DEFAULT 'active',
    original_filename VARCHAR(255),
    created_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    search_vector tsvector GENERATED ALWAYS AS (
        to_tsvector('russian', COALESCE(title, '') || ' ' || COALESCE(author, ''))
    ) STORED
);

CREATE INDEX IF NOT EXISTS idx_books_status ON books (status);
CREATE INDEX IF NOT EXISTS idx_books_norm_title ON books (normalized_title);
CREATE INDEX IF NOT EXISTS idx_books_norm_isbn ON books (normalized_isbn) WHERE normalized_isbn IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_books_genre ON books (LOWER(genre));
CREATE INDEX IF NOT EXISTS idx_books_year ON books (year);
CREATE INDEX IF NOT EXISTS idx_books_search_vector ON books USING GIN (search_vector);
CREATE INDEX IF NOT EXISTS idx_books_author_trgm ON books USING GIN (author gin_trgm_ops);

CREATE TABLE IF NOT EXISTS book_files (
    object_key VARCHAR(255) PRIMARY KEY,
    book_id BIGINT NOT NULL UNIQUE REFERENCES books(id) ON DELETE CASCADE,
    content_type VARCHAR(100) NOT NULL,
    size_bytes BIGINT NOT NULL,
    pending_delete BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS shelves (
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    book_id BIGINT NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    added_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (user_id, book_id)
);

CREATE TABLE IF NOT EXISTS metadata_history (
    id BIGSERIAL PRIMARY KEY,
    book_id BIGINT NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    editor_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
    changes JSONB NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS reviews (
    id BIGSERIAL PRIMARY KEY,
    book_id BIGINT NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    rating SMALLINT CHECK (rating BETWEEN 1 AND 5),
    comment TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
