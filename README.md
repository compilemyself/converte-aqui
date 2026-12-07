# ConverteAqui

O ConverteAqui é uma aplicação web para converter, comprimir e redimensionar imagens. Desenvolvemos o sistema para que o usuário possa enviar uma imagem, ajustar o resultado, comparar uma prévia com o arquivo original e manter suas conversões organizadas em um histórico vinculado à própria conta.

A versão atual inclui cadastro e autenticação, envio de imagens, processamento no backend, armazenamento no Supabase e histórico com downloads e exclusões. Trabalhamos com os formatos JPEG, PNG e WebP e oferecemos dois modos de controle de qualidade: ajuste manual e ajuste orientado pela métrica PSNR.

O projeto atende ao tema **Construção e Avaliação de uma Arquitetura de Sistemas Integrada via Serviços REST** do Projeto Integrador IV-B da **Universidade Católica de Pelotas** (UCPel).

## Funcionalidades

- Cadastro de contas e autenticação de usuários por meio de tokens JWT.
- Envio de imagens nos formatos JPEG, PNG e WebP, com validação do conteúdo antes do armazenamento.
- Conversão entre os formatos aceitos, incluindo suporte ao WebP sem perdas.
- Ajuste manual de qualidade ou seleção automática com base em uma meta de PSNR.
- Redimensionamento com preservação da proporção, dimensões personalizadas ou proporções predefinidas.
- Histórico individual de imagens originais e convertidas, com opções para visualizar, baixar e excluir arquivos.

A prévia apresentada durante o ajuste dos parâmetros é gerada diretamente no navegador. Ela permite visualizar o enquadramento e estimar o tamanho do arquivo resultante, mas não substitui o processamento definitivo. A conversão efetiva é realizada pela API com Pillow, e as informações apresentadas após o processamento correspondem ao arquivo realmente produzido.

## Como a aplicação funciona

Organizamos o projeto em duas partes principais: o cliente web e a API REST. O cliente foi desenvolvido em PHP, HTML, CSS e JavaScript. Ele apresenta a interface, mantém a sessão do usuário e envia as operações à API. No modo padrão, as chamadas passam por `frontend/public/api.php`, um proxy PHP restrito às rotas da aplicação. Assim, o navegador conversa com a mesma origem do cliente, enquanto o PHP encaminha as requisições à API por HTTP.

A API foi desenvolvida em Python com FastAPI. Ela recebe e valida as requisições, verifica a identidade e a propriedade dos recursos, coordena o processamento e registra os metadados no PostgreSQL. Utilizamos SQLAlchemy para o acesso relacional e Pillow para ler, converter, comprimir e redimensionar as imagens.

Separamos os dados dos arquivos: o PostgreSQL armazena contas, metadados, parâmetros e relacionamentos; os arquivos binários ficam no bucket privado `converte-aqui`, no Supabase Storage. Quando uma conversão é solicitada, a API recupera o original do bucket, trabalha com arquivos temporários, produz o resultado com Pillow, envia a nova versão ao Storage e registra a conversão no banco. O navegador recebe os metadados em JSON e solicita os arquivos para download por rotas autenticadas da API.

## Arquitetura e relação com o trabalho acadêmico

Desenvolvemos o ConverteAqui no Projeto Integrador IV-B da Universidade Católica de Pelotas (UCPel), relacionado ao tema **“Construção e Avaliação de uma Arquitetura de Sistemas Integrada via Serviços REST”**. Escolhemos uma aplicação de uso cotidiano para colocar em prática a comunicação entre componentes independentes, a exposição de recursos por uma API REST e a persistência em um banco de dados relacional.

Utilizamos o modelo MVC (Model–View–Controller) como referência para separar as responsabilidades, dentro de uma arquitetura organizada em camadas. A View corresponde ao cliente web; o Controller está representado pelas rotas da API FastAPI; e o Model reúne os modelos de dados, o acesso ao banco e as regras de negócio. Os serviços de processamento e armazenamento complementam essa divisão.

A solução utiliza HTTP para a comunicação entre cliente e API e JSON como formato de troca de dados. Também contempla operações GET, POST, PUT e DELETE, além de um banco PostgreSQL. Dessa forma, o projeto relaciona os requisitos acadêmicos a um fluxo funcional, em vez de limitar a implementação à exposição isolada de endpoints.

## Tecnologias

- **Cliente web:** PHP, HTML, CSS e JavaScript.
- **API REST:** Python, FastAPI e Uvicorn.
- **Dados e validação:** PostgreSQL, SQLAlchemy e Pydantic.
- **Processamento:** Pillow e NumPy, incluindo o cálculo de PSNR.
- **Arquivos:** Supabase Storage.
- **Ambiente local:** Docker Compose para disponibilizar um PostgreSQL local.
- **Testes:** pytest e httpx.

## Banco de dados e armazenamento

Utilizamos o PostgreSQL gerenciado pelo Supabase como banco compartilhado do projeto. A API conecta-se pelo Session Pooler, na porta 5432, com SSL obrigatório (`sslmode=require`). Para desenvolvimento isolado, também disponibilizamos um PostgreSQL local por Docker Compose.

O bucket `converte-aqui` é privado. O banco guarda apenas o caminho e os metadados dos arquivos, não os próprios bytes das imagens. Relacionamos as entidades da seguinte forma: um usuário pode ter várias imagens, e cada imagem pode ter várias conversões. As chaves estrangeiras e as restrições do banco ajudam a preservar essa integridade. A descrição completa está em [`docs/database.md`](docs/database.md).

# ConverteAqui

O ConverteAqui é uma aplicação web para converter, comprimir e redimensionar imagens. Desenvolvemos o sistema para que o usuário possa enviar uma imagem, ajustar o resultado, comparar uma prévia com o arquivo original e manter suas conversões organizadas em um histórico vinculado à própria conta.

A versão atual inclui cadastro e autenticação, envio de imagens, processamento no backend, armazenamento no Supabase e histórico com downloads e exclusões. Trabalhamos com os formatos JPEG, PNG e WebP e oferecemos dois modos de controle de qualidade: ajuste manual e ajuste orientado pela métrica PSNR.

O projeto atende ao tema **Construção e Avaliação de uma Arquitetura de Sistemas Integrada via Serviços REST**.

## Funcionalidades

- Cadastro de contas e autenticação de usuários por meio de tokens JWT.
- Envio de imagens nos formatos JPEG, PNG e WebP, com validação do conteúdo antes do armazenamento.
- Conversão entre os formatos aceitos, incluindo suporte ao WebP sem perdas.
- Ajuste manual de qualidade ou seleção automática com base em uma meta de PSNR.
- Redimensionamento com preservação da proporção, dimensões personalizadas ou proporções predefinidas.
- Histórico individual de imagens originais e convertidas, com opções para visualizar, baixar e excluir arquivos.

A prévia apresentada durante o ajuste dos parâmetros é gerada diretamente no navegador. Ela permite visualizar o enquadramento e estimar o tamanho do arquivo resultante, mas não substitui o processamento definitivo. A conversão efetiva é realizada pela API com Pillow, e as informações apresentadas após o processamento correspondem ao arquivo realmente produzido.

## Como a aplicação funciona

Organizamos o projeto em duas partes principais: o cliente web e a API REST. O cliente foi desenvolvido em PHP, HTML, CSS e JavaScript. Ele apresenta a interface, mantém a sessão do usuário e envia as operações à API. No modo padrão, as chamadas passam por `frontend/public/api.php`, um proxy PHP restrito às rotas da aplicação. Assim, o navegador conversa com a mesma origem do cliente, enquanto o PHP encaminha as requisições à API por HTTP.

A API foi desenvolvida em Python com FastAPI. Ela recebe e valida as requisições, verifica a identidade e a propriedade dos recursos, coordena o processamento e registra os metadados no PostgreSQL. Utilizamos SQLAlchemy para o acesso relacional e Pillow para ler, converter, comprimir e redimensionar as imagens.

Separamos os dados dos arquivos: o PostgreSQL armazena contas, metadados, parâmetros e relacionamentos; os arquivos binários ficam no bucket privado `converte-aqui`, no Supabase Storage. Quando uma conversão é solicitada, a API recupera o original do bucket, trabalha com arquivos temporários, produz o resultado com Pillow, envia a nova versão ao Storage e registra a conversão no banco. O navegador recebe os metadados em JSON e solicita os arquivos para download por rotas autenticadas da API.

## Arquitetura e relação com o trabalho acadêmico

Desenvolvemos o ConverteAqui no Projeto Integrador IV-B da Universidade Católica de Pelotas (UCPel), relacionado ao tema **“Construção e Avaliação de uma Arquitetura de Sistemas Integrada via Serviços REST”**. Escolhemos uma aplicação de uso cotidiano para colocar em prática a comunicação entre componentes independentes, a exposição de recursos por uma API REST e a persistência em um banco de dados relacional.

Utilizamos o modelo MVC (Model–View–Controller) como referência para separar as responsabilidades, dentro de uma arquitetura organizada em camadas. A View corresponde ao cliente web; o Controller está representado pelas rotas da API FastAPI; e o Model reúne os modelos de dados, o acesso ao banco e as regras de negócio. Os serviços de processamento e armazenamento complementam essa divisão.

A solução utiliza HTTP para a comunicação entre cliente e API e JSON como formato de troca de dados. Também contempla operações GET, POST, PUT e DELETE, além de um banco PostgreSQL. Dessa forma, o projeto relaciona os requisitos acadêmicos a um fluxo funcional, em vez de limitar a implementação à exposição isolada de endpoints.

## Tecnologias

- **Cliente web:** PHP, HTML, CSS e JavaScript.
- **API REST:** Python, FastAPI e Uvicorn.
- **Dados e validação:** PostgreSQL, SQLAlchemy e Pydantic.
- **Processamento:** Pillow e NumPy, incluindo o cálculo de PSNR.
- **Arquivos:** Supabase Storage.
- **Ambiente local:** Docker Compose para disponibilizar um PostgreSQL local.
- **Testes:** pytest e httpx.

## Banco de dados e armazenamento

Utilizamos o PostgreSQL gerenciado pelo Supabase como banco compartilhado do projeto. A API conecta-se pelo Session Pooler, na porta 5432, com SSL obrigatório (`sslmode=require`). Para desenvolvimento isolado, também disponibilizamos um PostgreSQL local por Docker Compose.

O bucket `converte-aqui` é privado. O banco guarda apenas o caminho e os metadados dos arquivos, não os próprios bytes das imagens. Relacionamos as entidades da seguinte forma: um usuário pode ter várias imagens, e cada imagem pode ter várias conversões. As chaves estrangeiras e as restrições do banco ajudam a preservar essa integridade. A descrição completa está em [`docs/database.md`](docs/database.md).

## Guia para execução local

Para executar a aplicação localmente, são necessários Git, Python 3.12 ou compatível com as dependências, PHP 8.1+ com a extensão cURL e Docker Desktop (ou Docker Engine com Docker Compose). As instruções abaixo consideram o Windows PowerShell; em Linux e macOS, os comandos são equivalentes, com as adaptações necessárias.

Clone o repositório e crie o arquivo de ambiente:

```powershell
git clone https://github.com/compilemyself/converte-aqui.git
cd converte-aqui
Copy-Item .env.example .env
```

No arquivo `.env`, configure `DATABASE_URL`, `SECRET_KEY`, `SUPABASE_URL` e `SUPABASE_SERVICE_ROLE_KEY`. Para utilizar o PostgreSQL local, inicie o serviço definido no Docker Compose:

```powershell
docker compose up -d db
```

Nesse caso, configure `DATABASE_URL` com a string de conexão correspondente ao banco local, conforme as definições do `docker-compose.yml`. Para utilizar o banco compartilhado, substitua apenas essa variável pela string do **Session Pooler** disponibilizada no painel do Supabase, mantendo `sslmode=require`. As demais configurações permanecem iguais.

Gere uma chave para os tokens com:

```powershell
py -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copie o resultado para `SECRET_KEY`. Mantenha o arquivo `.env` privado: ele já está incluído no `.gitignore` e não deve ser enviado ao repositório. A variável `SUPABASE_STORAGE_BUCKET` deve permanecer como `converte-aqui`.

Com o banco disponível e as variáveis de ambiente configuradas, prepare e inicie a API:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Em outro terminal, na raiz do repositório, inicie o cliente PHP:

```powershell
php -d upload_max_filesize=11M -d post_max_size=12M -S 127.0.0.1:8080 -t frontend/public
```

Acesse `http://127.0.0.1:8080/`. Por padrão, o cliente utiliza o proxy PHP, que encaminha as chamadas para `http://127.0.0.1:8000`. A API também disponibiliza `http://127.0.0.1:8000/api/v1/health` para verificar a conexão com o PostgreSQL.

O passo a passo de configuração do banco, execução e testes está em [`docs/guia-execucao-e-testes.md`](docs/guia-execucao-e-testes.md). A configuração do cliente está detalhada em [`docs/frontend.md`](docs/frontend.md).

## Documentação

- [`docs/arquitetura.md`](docs/arquitetura.md): componentes, responsabilidades e fluxo de processamento.
- [`docs/database.md`](docs/database.md): tabelas, relacionamentos, restrições e armazenamento.
- [`docs/endpoints.md`](docs/endpoints.md): rotas, autenticação, parâmetros e respostas da API.
- [`docs/frontend.md`](docs/frontend.md): funcionamento do cliente web e comunicação com a API.
- [`docs/guia-execucao-e-testes.md`](docs/guia-execucao-e-testes.md): preparação do ambiente e roteiro de testes.
- [`docs/riscos.md`](docs/riscos.md): medidas implementadas e pontos que exigem atenção.
- [`docs/postman/converte-aqui.postman_collection.json`](https://github.com/compilemyself/converte-aqui/blob/main/docs/postman/converte-aqui.postman_collection.json): coleção de requisições para testar a API no Postman.