-- Dados fictícios para testar a integração entre API e banco.
-- O hash abaixo é apenas um texto de exemplo, não corresponde a nenhuma senha.

INSERT INTO users (name, email, password_hash) VALUES
    ('Usuário Teste', 'teste@converteaqui.local', 'hash_de_exemplo');

INSERT INTO images (user_id, original_filename, storage_path, mime_type, format, size_bytes, width, height) VALUES
    (1, 'paisagem.jpg', 'originals/1/paisagem.jpg', 'image/jpeg', 'jpeg', 2457600, 4000, 3000),
    (1, 'logo.png',     'originals/1/logo.png',     'image/png',  'png',   184320,  800,  800);

INSERT INTO conversions (image_id, output_path, output_format, quality, target_width, target_height, resize_mode, output_size_bytes) VALUES
    (1, 'converted/1/paisagem.webp', 'webp', 75, 1920, 1440, 'contain', 312400);
