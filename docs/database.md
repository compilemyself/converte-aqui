# Banco de dados e armazenamento

O ConverteAqui utiliza PostgreSQL para os dados relacionais e Supabase Storage para os arquivos de imagem. Essa separação evita armazenar grandes conteúdos binários nas tabelas: o banco mantém metadados, parâmetros e caminhos, enquanto o bucket guarda os arquivos originais e convertidos.

## Ambiente

O banco compartilhado do projeto é um PostgreSQL gerenciado pelo Supabase, no projeto `ConverteAqui`, região `us-east-2`. A API conecta-se pelo Session Pooler, na porta 5432, com SSL obrigatório (`sslmode=require`). A string de conexão fica em `DATABASE_URL`, definida apenas no ambiente do backend.

Para desenvolvimento local, o repositório inclui um serviço PostgreSQL 18 no `docker-compose.yml`. A utilização do banco local exige apenas a alteração de `DATABASE_URL`; o restante da configuração permanece igual. O Supabase Storage continua sendo utilizado para armazenar os arquivos enviados e convertidos.

O bucket `converte-aqui` é privado. Sua configuração estabelece limite de 10 MB por arquivo e aceita os tipos MIME `image/jpeg`, `image/png` e `image/webp`. A API utiliza a URL do projeto e a chave de serviço do Supabase para operar no Storage. Essas credenciais não devem ser expostas ao cliente.

## Relacionamentos

O modelo possui três entidades principais:

- `users`: representa as contas cadastradas.
- `images`: representa os arquivos originais enviados por cada conta.
- `conversions`: representa cada versão produzida a partir de uma imagem.

Um usuário pode possuir várias imagens, e uma imagem pode possuir várias conversões. Toda imagem pertence a um usuário e toda conversão pertence a uma imagem. No banco, essas relações são implementadas por chaves estrangeiras com `ON DELETE CASCADE`: a exclusão de um usuário remove os registros de suas imagens, e a exclusão de uma imagem remove os registros das conversões associadas.

## Tabelas

### `users`

- `id`: chave primária `BIGSERIAL`, gerada automaticamente.
- `name`: nome de exibição, obrigatório, até 100 caracteres.
- `email`: obrigatório, até 255 caracteres e único.
- `password_hash`: hash Argon2 da senha; a senha original não é armazenada.
- `created_at`: data de criação, preenchida com `now()`.

### `images`

- `id`: chave primária `BIGSERIAL`.
- `user_id`: chave estrangeira obrigatória para `users.id`.
- `original_filename`: nome original do arquivo, até 255 caracteres.
- `storage_path`: caminho do objeto no bucket, até 500 caracteres.
- `mime_type` e `format`: tipo MIME e formato identificado (`jpeg`, `png` ou `webp`).
- `size_bytes`: tamanho original em bytes, sempre positivo.
- `width` e `height`: dimensões originais em pixels, sempre positivas.
- `uploaded_at`: data do envio, preenchida com `now()`.

### `conversions`

- `id`: chave primária `BIGSERIAL`.
- `image_id`: chave estrangeira obrigatória para `images.id`.
- `output_path`: caminho do arquivo convertido no bucket.
- `output_format`: formato de saída (`jpeg`, `png` ou `webp`).
- `quality`: qualidade efetiva utilizada, quando aplicável. A restrição do banco permite valores de 1 a 100; a API atualmente limita o controle manual a 1–95.
- `target_width` e `target_height`: dimensões produzidas, quando aplicável; devem ser positivas.
- `resize_mode`: estratégia de ajuste registrada (`contain`, `cover` ou `stretch`), quando aplicável.
- `output_size_bytes`: tamanho do arquivo resultante em bytes, sempre positivo.
- `params`: coluna `JSONB` que preserva o conjunto de parâmetros da conversão, incluindo o modo de qualidade e os dados relacionados ao PSNR.
- `created_at`: data da conversão, preenchida com `now()`.

As colunas específicas de `conversions` permitem consultar informações comuns sem interpretar o JSON. A coluna `params` complementa esses campos ao preservar o conjunto completo de opções recebido pela API e informações calculadas durante o processamento, como o PSNR alcançado e o resultado da meta configurada.

## Restrições e índices

O PostgreSQL aplica restrições como uma segunda camada de integridade, complementando a validação feita pela API:

- `users.email` é único, impedindo o cadastro repetido do mesmo endereço.
- Os formatos de entrada e saída são limitados a `jpeg`, `png` e `webp`.
- Tamanhos de arquivo e dimensões precisam ser positivos.
- A qualidade registrada deve ficar entre 1 e 100, quando informada.
- `resize_mode`, quando informado, deve corresponder a `contain`, `cover` ou `stretch`.
- As chaves estrangeiras preservam as relações entre usuários, imagens e conversões e aplicam exclusão em cascata aos registros dependentes.

Além dos índices das chaves primárias e da unicidade do e-mail, existem `idx_images_user_id`, utilizado nas consultas de imagens por usuário, e `idx_conversions_image_id`, utilizado para localizar as versões de uma imagem.

## Segurança e propriedade dos arquivos

O Row Level Security (RLS) está ativado nas três tabelas do Supabase, sem políticas públicas de acesso. O backend utiliza a conexão direta PostgreSQL pelo Session Pooler; o navegador não se conecta ao banco. A aplicação também verifica a propriedade em suas consultas: cada rota autenticada identifica o usuário pelo token JWT e filtra os registros por esse usuário. Quando uma imagem ou conversão não pertence à conta autenticada, a API responde `404`.

O bucket de imagens é privado. Os caminhos seguem o padrão `users/{user_id}/originals/{identificador}.{ext}` para originais e `users/{user_id}/converted/{identificador}.{ext}` para resultados. Antes de baixar ou remover um objeto, a API valida o formato do caminho e o identificador do usuário. Os downloads passam pelo backend, que verifica a propriedade antes de recuperar o conteúdo.

As credenciais `DATABASE_URL`, `SUPABASE_URL` e `SUPABASE_SERVICE_ROLE_KEY` ficam em variáveis de ambiente do servidor. Nenhum valor real dessas credenciais é incluído no repositório; apenas o modelo `.env.example` é versionado.

## Scripts SQL

O diretório `backend/sql/` contém dois scripts:

- `001_criar_tabelas.sql` cria as três tabelas, as restrições, os índices e a coluna `params` (`JSONB`) de `conversions`.
- `002_dados_teste.sql` insere uma conta e registros fictícios para apoiar verificações da integração.

O script de dados de teste insere metadados no PostgreSQL, mas não envia arquivos ao Supabase Storage. Por isso, os registros de demonstração não representam objetos reais do bucket e não devem ser usados para validar miniaturas ou downloads. Para testar o fluxo completo, é necessário criar uma conta pela aplicação e enviar imagens reais.

Em um banco Supabase novo, execute `001_criar_tabelas.sql` no SQL Editor. Caso sejam necessários registros fictícios, execute `002_dados_teste.sql` em seguida. O banco compartilhado já preparado não deve receber novamente esses scripts sem uma verificação prévia do estado atual das tabelas.