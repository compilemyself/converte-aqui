# Guia de execução e testes

Este guia descreve como executar o ConverteAqui localmente e conferir o fluxo pela interface. A execução requer três componentes disponíveis: PostgreSQL, API FastAPI e cliente PHP. O PostgreSQL pode ser utilizado localmente, por meio do Docker Compose, ou pelo banco compartilhado do Supabase. Em ambos os casos, o Supabase Storage permanece responsável pelos arquivos originais e convertidos.

## Pré-requisitos

- Git.
- Python 3.12 ou versão compatível com as dependências do projeto.
- PHP 8.1 ou superior com a extensão cURL habilitada, ou Docker para executar o cliente pela imagem preparada.
- Acesso ao projeto Supabase e às credenciais do Storage.
- Docker Desktop com Compose, caso seja utilizado o PostgreSQL local.

## 1. Obter o projeto e configurar o ambiente

No PowerShell:

```powershell
git clone https://github.com/compilemyself/converte-aqui.git
cd converte-aqui
Copy-Item .env.example .env
```

Edite o `.env` e configure as variáveis abaixo:

- `DATABASE_URL`: conexão PostgreSQL utilizada pela API.
- `SECRET_KEY`: chave privada usada para assinar os tokens JWT. Deve ter pelo menos 32 caracteres.
- `SUPABASE_URL`: URL do projeto Supabase.
- `SUPABASE_SERVICE_ROLE_KEY`: chave de serviço utilizada exclusivamente pelo backend para acessar o Storage.
- `SUPABASE_STORAGE_BUCKET`: nome do bucket, `converte-aqui`.

Para gerar uma chave JWT no PowerShell:

```powershell
py -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copie o valor gerado para `SECRET_KEY`. Não compartilhe esse valor nem envie o `.env` ao GitHub.

## 2. Preparar o PostgreSQL e o Storage

O PostgreSQL pode ser executado localmente com Docker Compose ou utilizado por meio do banco compartilhado do Supabase. A escolha entre essas opções exige apenas a alteração de `DATABASE_URL`. As demais variáveis de ambiente permanecem iguais.

### Banco compartilhado: Supabase

No painel do projeto `ConverteAqui`, acesse as informações de conexão e utilize o **Session Pooler**, na porta 5432. A URL deve usar o driver `postgresql+psycopg` e exigir SSL com `sslmode=require`. Um exemplo de formato é:

```text
postgresql+psycopg://postgres.ID_DO_PROJETO:SENHA@HOST_DO_POOLER:5432/postgres?sslmode=require
```

Substitua os valores de exemplo pelos dados do painel. Caso a senha contenha caracteres especiais, codifique-os para uso em uma URL.

Em um banco ainda não preparado, abra o SQL Editor do Supabase e execute `backend/sql/001_criar_tabelas.sql`. Esse script cria `users`, `images` e `conversions`, incluindo a coluna `params` do tipo JSONB. Se também forem necessários registros fictícios para uma verificação inicial, execute `backend/sql/002_dados_teste.sql` depois.

O script de teste cria metadados, mas não envia imagens ao bucket. Portanto, miniaturas e downloads associados a esses registros não representam arquivos reais. Para testar a aplicação de ponta a ponta, crie uma conta pela interface e envie imagens reais.

No Supabase, o Row Level Security (RLS) deve estar habilitado nas três tabelas, sem políticas de acesso público. Para reproduzir essa configuração em uma instalação nova, execute:

```sql
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE images ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversions ENABLE ROW LEVEL SECURITY;
```

Confirme também que o bucket `converte-aqui` existe, está privado e aceita apenas `image/jpeg`, `image/png` e `image/webp`, com limite de 10 MB por arquivo.

O banco compartilhado já preparado não deve receber novamente os scripts de criação sem uma verificação prévia do estado das tabelas. Nesse caso, basta configurar a `DATABASE_URL` correspondente e as credenciais do Storage no `.env`.

### Banco local: PostgreSQL com Docker

Para utilizar o banco local definido no `docker-compose.yml`, configure `DATABASE_URL` com a string de conexão correspondente ao serviço. A configuração padrão é semelhante a:

```text
DATABASE_URL=postgresql+psycopg://imgcvsr:change_me@localhost:5432/img_conversor
```

Ajuste usuário, senha ou porta conforme as definições do `.env` e inicie o serviço:

```powershell
docker compose up -d db
docker compose ps
```

Crie as tabelas e, opcionalmente, carregue os dados fictícios:

```powershell
Get-Content backend/sql/001_criar_tabelas.sql | docker compose exec -T db psql -U imgcvsr -d img_conversor
Get-Content backend/sql/002_dados_teste.sql | docker compose exec -T db psql -U imgcvsr -d img_conversor
```

Se os valores de `POSTGRES_USER` ou `POSTGRES_DB` forem diferentes, ajuste os comandos. Mesmo com PostgreSQL local, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` e `SUPABASE_STORAGE_BUCKET` continuam necessários, pois os arquivos permanecem armazenados no Supabase Storage.

## 3. Instalar dependências e executar os testes

No PowerShell, entre na pasta `backend` e prepare o ambiente Python:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Execute a suíte automatizada:

```powershell
python -m pytest -q
```

Os testes cobrem validação dos parâmetros, conversão e redimensionamento, cálculo de PSNR, autenticação, limitação de requisições, operações de armazenamento e um fluxo autenticado da API. Os testes utilizam recursos controlados e não devem exigir alterações no banco de produção ou no bucket compartilhado.

## 4. Iniciar a API

Ainda na pasta `backend`, execute:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Mantenha esse terminal aberto. Confira a conexão com o banco acessando:

```text
http://127.0.0.1:8000/api/v1/health
```

Com o banco disponível, a rota deve retornar HTTP `200` e `database: "ok"`. Se o PostgreSQL estiver inacessível, a resposta será HTTP `503`. Durante o desenvolvimento, a documentação interativa também fica disponível em `http://127.0.0.1:8000/docs`.

## 5. Iniciar o cliente PHP

Abra outro terminal na raiz do repositório e execute:

```powershell
php -d upload_max_filesize=11M -d post_max_size=12M -S 127.0.0.1:8080 -t frontend/public
```

Acesse `http://127.0.0.1:8080/`. O navegador utilizará o proxy `frontend/public/api.php`, que encaminha as requisições à API na porta 8000.

Se a API estiver em outro endereço, defina `API_INTERNAL_URL` no ambiente do processo PHP antes de iniciar o servidor. Em PowerShell, por exemplo:

```powershell
$env:API_INTERNAL_URL = "http://127.0.0.1:8001"
```

## 6. Conferência do fluxo pela interface

Para testar diferentes comportamentos, utilize uma fotografia JPEG e uma imagem PNG com transparência. Depois de criar uma conta, percorra o fluxo:

1. Saia da conta e entre novamente para conferir cadastro e login.
2. Selecione uma imagem pelo botão e confirme que a prévia local aparece antes do envio.
3. Envie a imagem e confira se o cliente abre a área de edição.
4. Altere o formato de saída entre JPEG, PNG e WebP.
5. Teste o controle manual de qualidade e, para JPEG ou WebP com perdas, o modo PSNR com uma meta configurável.
6. Experimente WebP sem perdas e confira que os controles incompatíveis são desabilitados.
7. Redimensione usando uma proporção predefinida e depois dimensões personalizadas, testando `Conter` e `Preencher`.
8. Gere uma conversão e compare os dados do resultado salvo com a prévia temporária. O tamanho definitivo pode ser diferente da estimativa.
9. Acesse o Histórico e confira o original e a versão convertida.
10. Baixe o original e a conversão, crie uma nova versão a partir do original e teste a exclusão de uma versão.
11. Exclua uma imagem e confirme que suas conversões também são removidas.
12. Crie uma segunda conta e confirme que ela não enxerga os arquivos da primeira.

Para verificar a separação entre contas diretamente, registre o ID de uma imagem da primeira conta e consulte `GET /api/v1/images/{image_id}` usando o token da segunda. A API deve responder `404`, assim como nas tentativas de download de recursos alheios.

A coleção [`postman/converte-aqui.postman_collection.json`](https://github.com/compilemyself/converte-aqui/blob/main/docs/postman/converte-aqui.postman_collection.json) contém requisições para cadastro, login, consulta de usuário, upload, conversão, histórico, downloads, renomeação e exclusões.

## 7. Problemas comuns

- **A API retorna `503` no health check:** confira se o PostgreSQL está ativo e se `DATABASE_URL` aponta para o host, porta, banco e credenciais corretos. Para o Supabase, confira também `sslmode=require`.
- **Cadastro ou login retorna `503` por configuração de autenticação:** confira se `SECRET_KEY` existe e possui pelo menos 32 caracteres; reinicie a API depois de alterar o `.env`.
- **Upload ou conversão retorna `503` por armazenamento:** confira `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, o nome do bucket e se ele está acessível pelo backend.
- **O proxy PHP informa que cURL não está habilitado:** habilite a extensão cURL na configuração do PHP e reinicie o servidor.
- **O upload falha perto de 2 MB:** aumente `upload_max_filesize` e `post_max_size` do PHP, como no comando apresentado anteriormente.
- **O arquivo é recusado:** confirme o formato real, o limite de 10 MB, o limite de 16 megapixels e que a imagem não é animada.
- **A prévia não corresponde exatamente ao resultado:** isso é esperado. A prévia é produzida pelo navegador e serve para orientar os ajustes; o resultado definitivo é criado pelo Pillow.
- **Os registros da conta de demonstração não têm miniaturas ou downloads:** o script SQL de teste insere metadados, não arquivos no bucket. Crie uma conta e envie uma imagem real para testar o fluxo completo.

## Encerrar

Utilize `Ctrl+C` nos terminais da API e do PHP. Se o PostgreSQL local foi iniciado pelo Docker Compose, ele pode ser interrompido com:

```powershell
docker compose stop db
```