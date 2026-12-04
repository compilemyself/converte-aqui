# ConverteAqui

Aplicação web para conversão, compressão e redimensionamento de imagens, com contas de usuário e histórico individual. O projeto atende ao tema **Construção e Avaliação de uma Arquitetura de Sistemas Integrada via Serviços REST**.

> **Estado atual (entrega parcial):** a API FastAPI está integrada ao PostgreSQL e possui as rotas `/`, `/api/v1/health` (que verifica o banco) e a consulta de imagens (`GET /api/v1/images` e `GET /api/v1/images/{image_id}`). O banco de desenvolvimento compartilhado fica no Supabase, e o Docker Compose permanece como alternativa local. O cliente PHP apresenta a página inicial, mas ainda não consome a API. Autenticação, envio de arquivos, processamento de imagens e histórico ainda serão implementados.

## 1. Funcionalidades previstas

- Cadastro e autenticação de usuários.
- Envio de imagens.
- Compressão para redução do tamanho dos arquivos.
- Conversão entre JPEG, PNG e WebP.
- Redimensionamento com preservação ou alteração das proporções.
- Histórico individual de imagens e conversões.
- Visualização de metadados e download dos resultados.

Os arquivos originais e convertidos serão armazenados no sistema de arquivos do servidor. O PostgreSQL armazenará os metadados, parâmetros, caminhos e relacionamentos entre os registros.

Nesta etapa já estão implementados o esquema relacional, os modelos de dados, a verificação de saúde da API e do banco, e a consulta de imagens em JSON. As demais funcionalidades acima seguem como planejamento.

## 2. Arquitetura proposta

A aplicação será organizada em três camadas, utilizando o padrão arquitetural MVC (Model–View–Controller) como referência para a separação de responsabilidades.

1. **View (Apresentação):** cliente web desenvolvido em PHP, HTML, CSS e JavaScript, responsável pela interface e interação com o usuário. O PHP consome a API por HTTP e não acessa diretamente o PostgreSQL.
2. **Controller (Controle):** endpoints da API REST desenvolvida com FastAPI, responsáveis por receber requisições, validar parâmetros, controlar o fluxo das operações e encaminhar solicitações aos serviços correspondentes.
3. **Model (Modelo):** componentes responsáveis pela representação dos dados, acesso ao PostgreSQL e execução das regras de negócio. Inclui os serviços de processamento de imagens com Pillow, ainda não implementados.

A persistência será realizada no PostgreSQL, enquanto os arquivos originais e convertidos serão armazenados separadamente na pasta `storage/`.

```mermaid
flowchart TD
    A[Usuário] --> B[View - Cliente PHP]
    B <-->|HTTP / JSON| C[Controller - FastAPI]
    C --> D[Model - Modelos e serviços]
    D --> E[PostgreSQL]
    D --> F[Armazenamento de imagens]
    D --> G[Processamento com Pillow]
    G --> F
```

Detalhes em `docs/arquitetura.md`.

## 3. Relação com o plano de execução

| Exigência | Aplicação no projeto |
|---|---|
| Arquitetura e padrões | Arquitetura em camadas e aplicação do padrão MVC |
| Sistema que exponha dados via REST | API FastAPI com recursos de usuários, imagens e conversões (consulta de imagens e `health` implementadas) |
| XML ou JSON | JSON como formato principal de comunicação |
| Cliente web JSP ou PHP | Cliente PHP complementado por HTML, CSS e JavaScript (página inicial; consumo da API pendente) |
| Métodos GET, POST, PUT e DELETE | Operações de consulta, criação, atualização e exclusão de recursos (`GET` implementado) |
| Banco relacional | PostgreSQL para usuários, imagens e conversões (integrado à API) |
| Testes HTTP | Postman e documentação interativa do FastAPI em `/docs` (testes manuais realizados nesta etapa) |

## 4. Estrutura do repositório

```text
converte-aqui/
├── backend/
│   ├── app/
│   │   ├── api/v1/endpoints/   # Rotas REST por recurso
│   │   ├── core/               # Configurações (leitura do .env)
│   │   ├── db/                 # Conexão e sessões do PostgreSQL
│   │   ├── models/             # Modelos das entidades (User, Image, Conversion)
│   │   ├── schemas/            # Validação e representação dos dados
│   │   ├── services/           # Regras e processamento de imagens (previsto)
│   │   └── main.py             # Criação da aplicação FastAPI
│   ├── sql/                    # Scripts de criação das tabelas e dados de teste
│   ├── alembic/versions/       # Migrações do banco (previsto)
│   ├── tests/                  # Testes automatizados (previsto)
│   └── requirements.txt        # Dependências Python
├── frontend/
│   └── public/                 # Raiz pública do cliente PHP e assets
├── storage/
│   ├── originals/              # Imagens originais
│   └── converted/              # Arquivos convertidos
├── docs/                       # Documentação técnica
├── .env.example                # Modelo das variáveis locais
├── .gitignore                  # Arquivos ignorados pelo Git
├── docker-compose.yml          # PostgreSQL local
└── README.md                   # Visão geral e instruções
```

### Entidades

- `users`: conta, e-mail único, hash da senha e data de criação.
- `images`: proprietário, nome, formato, dimensões, tamanho e caminho do original.
- `conversions`: imagem de origem, formato, qualidade e parâmetros, dimensões finais, caminho, tamanho e data.

Um usuário pode possuir várias imagens, e cada imagem pode possuir várias conversões (relações 1:N, implementadas por chaves estrangeiras com exclusão em cascata). Quando a autenticação for implementada, as operações deverão verificar a propriedade do recurso pelo usuário autenticado. Mais detalhes em `docs/database.md`.

## 5. Tecnologias

| Parte | Tecnologia |
|---|---|
| Cliente web | PHP, HTML, CSS e JavaScript |
| API REST | Python e FastAPI |
| Servidor ASGI | Uvicorn |
| Banco de dados | PostgreSQL (17 no Supabase; 18 no Docker Compose) |
| ORM | SQLAlchemy (driver `psycopg`) |
| Validação e formato das respostas | Pydantic |
| Migrações | Alembic (previsto; hoje o esquema é criado por scripts SQL) |
| Processamento de imagens | Pillow (previsto) |
| Ambiente local | Docker Compose |
| Testes HTTP | Postman e `/docs` (testes manuais) |
| Testes automatizados | pytest e httpx (previsto) |
| Versionamento | Git e GitHub |

## 6. Preparação do ambiente

### Pré-requisitos

Git, Docker com Compose, Python 3.12 (ou compatível com as dependências) e PHP com a extensão cURL habilitada. Postman é recomendado para os testes HTTP.

### 6.1. Clonar o repositório

```bash
git clone https://github.com/compilemyself/converte-aqui.git
cd converte-aqui
```

### 6.2. Criar `.env` local

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Linux/macOS:

```bash
cp .env.example .env
```

Personalize as variáveis necessárias em `.env`; a principal é `DATABASE_URL`, lida pela API ao iniciar (sem ela, a aplicação não sobe). Esse arquivo já está protegido contra inclusão no Git por meio do `.gitignore` e não deve ser enviado ao GitHub.

### 6.3. Iniciar PostgreSQL

```bash
docker compose up -d db
docker compose ps
```

A porta padrão é `5432`. Se estiver ocupada, altere `POSTGRES_PORT` no `.env` e ajuste a porta correspondente na configuração de conexão do backend.

**Alternativa: banco no Supabase.** Em vez do Docker, o projeto pode usar o PostgreSQL gerenciado do Supabase, que é o ambiente de desenvolvimento compartilhado do grupo. Nesse caso, não é necessário executar `docker compose`: basta preencher `DATABASE_URL` no `.env` com a URL do *Session pooler* (ver comentário no `.env.example`), que o Supabase recomenda para redes limitadas a IPv4.

O volume `postgres_data` preserva os dados do banco entre reinicializações dos containers. Evite executar `docker compose down -v`, pois a opção `-v` remove os volumes e apaga os dados locais.

**Criar as tabelas.** Em qualquer um dos bancos, as tabelas são criadas com os scripts de `backend/sql/`: `001_criar_tabelas.sql` cria o esquema e `002_dados_teste.sql` insere dados fictícios usados na verificação da integração.

No Docker (Linux/macOS):

```bash
docker compose exec -T db psql -U imgcvsr -d img_conversor < backend/sql/001_criar_tabelas.sql
docker compose exec -T db psql -U imgcvsr -d img_conversor < backend/sql/002_dados_teste.sql
```

No Docker (Windows PowerShell):

```powershell
Get-Content backend/sql/001_criar_tabelas.sql | docker compose exec -T db psql -U imgcvsr -d img_conversor
Get-Content backend/sql/002_dados_teste.sql | docker compose exec -T db psql -U imgcvsr -d img_conversor
```

Se `POSTGRES_USER` ou `POSTGRES_DB` forem alterados no `.env`, use os novos valores nos comandos. No Supabase, cole o conteúdo de cada script no SQL Editor do painel. Em seguida, ative a segurança em nível de linha (RLS) nas três tabelas, sem criar políticas:

```sql
ALTER TABLE users       ENABLE ROW LEVEL SECURITY;
ALTER TABLE images      ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversions ENABLE ROW LEVEL SECURITY;
```

### 6.4. Criar ambiente Python

Na pasta `backend/`:

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Linux/macOS:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### 6.5. Executar API

Ainda em `backend/`:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- `http://127.0.0.1:8000/` — informações básicas da API.
- `http://127.0.0.1:8000/api/v1/health` — disponibilidade da API e do banco.
- `http://127.0.0.1:8000/api/v1/images` — imagens cadastradas.
- `http://127.0.0.1:8000/docs` — documentação interativa.
- `http://127.0.0.1:8000/redoc` — documentação ReDoc.

**Nota:** `/api/v1/health` confirma que a API está respondendo e que o PostgreSQL está acessível. Se o banco estiver fora do ar, a rota responde 503. Exemplos de resposta e os testes realizados estão em `docs/endpoints.md`.

### 6.6. Executar cliente PHP

Na raiz do repositório, em outro terminal:

```bash
php -d upload_max_filesize=11M -d post_max_size=12M -S 127.0.0.1:8080 -t frontend/public
```

Acesse `http://127.0.0.1:8080/`. O cliente oferece cadastro e login, envio por botão ou arrastar e soltar, ajustes de formato, compressão e dimensões com prévia, comparação com o original, histórico e downloads. As chamadas passam por `frontend/public/api.php`, um proxy restrito às rotas da API, porque a API não habilita CORS. A API precisa estar em execução com `SECRET_KEY` configurada (mínimo de 32 caracteres). Detalhes, variáveis opcionais e roteiro de teste em `docs/frontend.md`.

## 7. Colaboração com Git

1. Atualizar a branch `main` antes de iniciar uma tarefa.
2. Criar uma branch específica, como `feature/database-setup` ou `feature/api-health`.
3. Desenvolver e testar localmente.
4. Enviar a branch e abrir um Pull Request.
5. Solicitar a revisão de outro integrante antes de integrar as alterações à `main`.

O desenvolvimento deve ocorrer em branches separadas, evitando alterações diretamente na `main`. Não devem ser versionados o `.env`, ambientes virtuais, imagens enviadas pelos usuários ou dados locais do PostgreSQL.

## 8. Documentação complementar

- `docs/arquitetura.md`: arquitetura, camadas, comunicação entre componentes e requisitos.
- `docs/database.md`: entidades, relacionamentos e estado da implementação do banco.
- `docs/endpoints.md`: contrato, exemplos de resposta e testes da API.
- `docs/riscos.md`: riscos identificados e medidas de tratamento.
- `docs/frontend.md`: estrutura, execução, fluxo e testes do cliente web.
- `docs/guia-execucao-e-testes.md`: passo a passo no Windows para executar o sistema completo e testá-lo pela interface.