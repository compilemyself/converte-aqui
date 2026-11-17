
# Arquitetura

Este documento descreve a organização da aplicação, o caminho de uma requisição pela API e o que já está implementado. A fundamentação teórica e os requisitos completos estão no relatório técnico da entrega parcial do Projeto Integrador IV-B (UCPel).

## Camadas e padrão arquitetural

A aplicação é organizada em camadas (apresentação, comunicação, serviços, processamento e persistência), utilizando o padrão arquitetural MVC (Model–View–Controller) como referência para a separação de responsabilidades. O MVC organiza modelo, visão e controlador; a arquitetura em camadas organiza o sistema como um todo, inclusive o processamento de imagens e o armazenamento de arquivos.

1. **Apresentação (View):** cliente web desenvolvido em PHP, HTML, CSS e JavaScript, responsável pela interface e interação com o usuário. O PHP consumirá a API por HTTP; o cliente não acessa diretamente o PostgreSQL. Hoje o cliente serve apenas a página inicial.

2. **Controle (Controller):** endpoints da API REST desenvolvida em FastAPI, responsáveis por receber requisições, validar parâmetros, controlar o fluxo das operações e encaminhar as solicitações aos serviços correspondentes. Estão implementadas as rotas `health` e `images` (consulta), em `backend/app/api/v1/endpoints/`.

3. **Modelo e serviços (Model):** componentes responsáveis pela representação dos dados, acesso ao PostgreSQL e execução das regras de negócio. Inclui também os serviços de processamento de imagens com Pillow. Os modelos SQLAlchemy (`User`, `Image`, `Conversion`) e o acesso ao banco já estão implementados; a pasta `services/` e o processamento com Pillow ainda estão previstos.

A persistência é realizada no PostgreSQL, enquanto os arquivos originais e convertidos serão armazenados no sistema de arquivos (`storage/originals` e `storage/converted`).

## Organização do backend

```text
backend/app/
├── main.py             # Cria a aplicação, registra as rotas e o tratador de erros de banco
├── core/config.py      # Lê DATABASE_URL e STORAGE_ROOT do .env
├── db/session.py       # Engine, sessão por requisição e classe Base
├── models/             # User, Image, Conversion (SQLAlchemy)
├── schemas/            # HealthStatus, ErrorMessage, ImageRead (Pydantic)
├── api/v1/             # Router e endpoints (health, images) sob /api/v1
└── services/           # Reservada para regras de negócio e processamento
```

Tomando `GET /api/v1/images/1` como exemplo: o router direciona a chamada para a rota de imagens; a dependência `get_db` abre uma sessão do SQLAlchemy para a requisição e a fecha ao final; a rota consulta o modelo `Image` e responde `404` se o registro não existe; o *schema* `ImageRead` define os campos que saem em JSON. Se o banco não responder, a exceção é capturada em `main.py` e convertida em `503`, em vez de um `500` genérico.

## Decisões de projeto

- **Arquivos no sistema de arquivos, metadados no banco.** A tabela `images` guarda apenas o caminho (`storage_path`) do arquivo, que não é devolvido pela API para não expor a estrutura de diretórios do servidor.
- **Integridade também no banco.** Formatos aceitos, intervalo de qualidade, dimensões positivas, e-mail único e exclusão em cascata são restrições do PostgreSQL, que rejeita valores inválidos mesmo que uma validação da API falhe.
- **Falha de banco tratada.** A conexão tem limite de 5 segundos e as rotas que dependem do banco respondem `503 Service Unavailable` (código que a RFC 9110 reserva para servidores temporariamente incapazes de atender à requisição) quando ele está indisponível.
- **Banco compartilhado e banco local.** O grupo desenvolve contra um PostgreSQL 17 no Supabase; o Docker Compose (PostgreSQL 18) segue como alternativa local. A API escolhe a conexão pela variável `DATABASE_URL`.
- **Esquema por scripts SQL, por enquanto.** Os arquivos de `backend/sql/` criam as tabelas; as migrações com Alembic estão previstas.

## Fluxo esperado de conversão

1. O usuário autentica-se no cliente web.
2. Envia uma imagem e seleciona formato, qualidade e dimensões.
3. A View encaminha a requisição à API REST.
4. O Controller recebe a solicitação e valida a propriedade do arquivo e os parâmetros.
5. Os serviços de aplicação executam as regras de negócio e utilizam Pillow para produzir o arquivo resultante.
6. O arquivo é salvo no armazenamento e os metadados são registrados no PostgreSQL.
7. A API retorna os dados da conversão em JSON.
8. A View apresenta a comparação e disponibiliza o resultado ao usuário.

Este é o fluxo-alvo da aplicação: os passos acima ainda não estão implementados. A redução de tamanho será informada como variação percentual de bytes, `(tamanho original − tamanho final) / tamanho original × 100`. Esse valor não mede a qualidade visual do resultado, que continua dependendo de avaliação visual.

## Requisitos

Os requisitos funcionais (RF01 a RF12) e não funcionais (RNF01 a RNF10) estão definidos no relatório. Nesta etapa, avançaram apenas os que dependem do banco e da estrutura da API: o histórico (RF11) está parcialmente atendido, com as tabelas criadas e a consulta de imagens implementada; confiabilidade e integridade (RNF05 e RNF06) têm tratamento parcial, com respostas `404` e `503` e restrições no banco; segurança (RNF04) conta com `storage_path` oculto e RLS no Supabase, mas ainda sem autenticação; e a separação entre interface, API, processamento e persistência (RNF07) já está refletida na estrutura de diretórios. Os demais seguem planejados.

## Estado atual

Estão implementados a aplicação FastAPI, a conexão com o PostgreSQL, os modelos das três entidades, as rotas `/`, `/api/v1/health`, `/api/v1/images` e `/api/v1/images/{image_id}`, o tratamento de `404` e `503` e a página PHP inicial. Os testes desta etapa foram manuais, pela documentação interativa, com a API local conectada ao banco no Supabase (ver `endpoints.md`). Consumo da API pelo cliente PHP, autenticação, envio de arquivos, processamento com Pillow, histórico de conversões, migrações com Alembic e testes automatizados serão adicionados em etapas posteriores.