-- ConverteAqui - criação das tabelas (PostgreSQL)
-- Baseado no modelo descrito em docs/database.md

CREATE TABLE IF NOT EXISTS users (
    id            BIGSERIAL    PRIMARY KEY,
    name          VARCHAR(100) NOT NULL,
    email         VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS images (
    id                BIGSERIAL    PRIMARY KEY,
    user_id           BIGINT       NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    original_filename VARCHAR(255) NOT NULL,
    storage_path      VARCHAR(500) NOT NULL,
    mime_type         VARCHAR(50)  NOT NULL,
    format            VARCHAR(10)  NOT NULL CHECK (format IN ('jpeg', 'png', 'webp')),
    size_bytes        BIGINT       NOT NULL CHECK (size_bytes > 0),
    width             INTEGER      NOT NULL CHECK (width > 0),
    height            INTEGER      NOT NULL CHECK (height > 0),
    uploaded_at       TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS conversions (
    id                BIGSERIAL    PRIMARY KEY,
    image_id          BIGINT       NOT NULL REFERENCES images(id) ON DELETE CASCADE,
    output_path       VARCHAR(500) NOT NULL,
    output_format     VARCHAR(10)  NOT NULL CHECK (output_format IN ('jpeg', 'png', 'webp')),
    quality           SMALLINT     CHECK (quality BETWEEN 1 AND 100),
    target_width      INTEGER      CHECK (target_width > 0),
    target_height     INTEGER      CHECK (target_height > 0),
    resize_mode       VARCHAR(20)  CHECK (resize_mode IN ('contain', 'cover', 'stretch')),
    params            JSONB,
    output_size_bytes BIGINT       NOT NULL CHECK (output_size_bytes > 0),
    created_at        TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_images_user_id      ON images(user_id);
CREATE INDEX IF NOT EXISTS idx_conversions_image_id ON conversions(image_id);