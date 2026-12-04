# Modelo de dados

O banco relacional é o PostgreSQL. Os arquivos de imagem ficam no armazenamento do servidor; o banco guarda metadados, caminhos e relacionamentos. O esquema está implementado e integrado à API.

## Entidades

### users

- `id`: chave primária.
- `name`: nome de exibição.
- `email`: e-mail único.
- `password_hash`: hash seguro da senha (Argon2); nunca armazenar senha em texto puro.
- `created_at`: data de criação.

### images

- `id`: chave primária.
- `user_id`: chave estrangeira para `users`.
- `original_filename`: nome original enviado.
- `storage_path`: caminho do arquivo original, relativo à raiz de armazenamento (não é devolvido pela API).
- `mime_type` e `format`: tipo/formato identificado (`jpeg`, `png` ou `webp`).
- `size_bytes`: tamanho original.
- `width` e `height`: dimensões originais em pixels.
- `uploaded_at`: data do envio.

### conversions

- `id`: chave primária.
- `image_id`: chave estrangeira para `images`.
- `output_path`: caminho do resultado.
- `output_format`: JPEG, PNG ou WebP.
- `quality`: parâmetro de qualidade (1 a 100), quando aplicável.
- `target_width` e `target_height`: dimensões solicitadas.
- `resize_mode`: estratégia de ajuste de proporção, quando aplicável: `contain` (preserva a imagem inteira, podendo gerar margens), `cover` (cobre a área de destino, cortando o excedente) ou `stretch` (ajusta os dois eixos independentemente e deforma a imagem).
- `output_size_bytes`: tamanho resultante.
- `params`: objeto JSON (JSONB) com o conjunto completo de parâmetros de processamento informados na conversão (`ProcessingParams`). As colunas acima continuam sendo o resumo validado pelo banco; `params` preserva os demais parâmetros para o histórico.
- `created_at`: data da conversão.

## Relacionamentos

- Um usuário possui várias imagens (1:N).
- Uma imagem pode possuir várias conversões (1:N).

As operações devem verificar se a imagem pertence ao usuário autenticado. Exclusões devem tratar os registros e os arquivos associados: a exclusão em cascata atua nos registros, e a remoção dos arquivos em `storage/` ficará a cargo da API.

## Estado da implementação

- As tabelas `users`, `images` e `conversions` estão criadas pelo script `backend/sql/001_criar_tabelas.sql`; o script `003_conversion_params.sql` acrescenta a coluna `params` em `conversions`; o script `002_dados_teste.sql` insere dados fictícios para testes (nos quais os caminhos seguem o formato `originals/{id_do_usuário}/{arquivo}`, relativo a `STORAGE_ROOT`).
- Os modelos SQLAlchemy correspondentes estão em `backend/app/models/`.
- Restrições aplicadas no banco: e-mail único, formatos aceitos (`jpeg`, `png`, `webp`), qualidade entre 1 e 100, dimensões e tamanhos positivos e exclusão em cascata (usuário → imagens → conversões). Há índices em `images(user_id)` e `conversions(image_id)`, que aceleram as consultas por proprietário e por imagem.
- O banco de desenvolvimento compartilhado está no Supabase (PostgreSQL 17 gerenciado); o Docker Compose (PostgreSQL 18) segue como alternativa local. A API escolhe a conexão pela variável `DATABASE_URL`. No Supabase, o RLS está ativado sem políticas nas três tabelas, de modo que os dados só são acessados pela API, por conexão direta. Os comandos para ativá-lo estão no README.
- As migrações com Alembic substituirão os scripts SQL na próxima etapa.