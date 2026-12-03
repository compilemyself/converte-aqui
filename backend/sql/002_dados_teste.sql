-- Dados fictícios para testar a integração entre API e banco.
-- Conta de demonstração: o hash Argon2 foi gerado pela própria API (POST /auth/register).
-- A senha não é versionada; ela é repassada aos integrantes por canal privado.

INSERT INTO users (name, email, password_hash) VALUES
    ('Conta Demonstração', 'demo@converteaqui.com.br', '$argon2id$v=19$m=65536,t=3,p=4$G9TFXqq+kUWOGznxNJtDbw$jlMgnr7ZefFobcDE8dmbCsiQwgJgHyaRBW3AKgMjG6M');

INSERT INTO images (user_id, original_filename, storage_path, mime_type, format, size_bytes, width, height) VALUES
    (1, 'paisagem.jpg', 'originals/1/paisagem.jpg', 'image/jpeg', 'jpeg', 2457600, 4000, 3000),
    (1, 'logo.png',     'originals/1/logo.png',     'image/png',  'png',   184320,  800,  800);

INSERT INTO conversions (image_id, output_path, output_format, quality, target_width, target_height, resize_mode, output_size_bytes) VALUES
    (1, 'converted/1/paisagem.webp', 'webp', 75, 1920, 1440, 'contain', 312400);
