# Cliente web (frontend)

Cliente em PHP, HTML, CSS e JavaScript (módulos ES nativos, sem etapa de build) que consome a API REST `/api/v1`.

## Estrutura

```text
frontend/public/
├── index.php              # Página única: layout, configuração pública e cabeçalhos de segurança (CSP)
├── api.php                # Proxy restrito do PHP para a API (rotas e métodos do contrato /api/v1)
└── assets/
    ├── css/style.css      # Tokens da marca, layout e componentes
    ├── images/            # Logos otimizados e favicon (originais em images/source/)
    └── js/
        ├── app.js         # Inicialização, sessão e navegação (#converter / #historico)
        ├── api.js         # Serviço HTTP central: URL base, Bearer, erros e endpoints
        ├── auth.js        # Sessão, login, cadastro e saída
        ├── upload.js      # Botão e arrastar/soltar, validação preliminar do arquivo
        ├── converter.js   # Envio, ajustes, prévia temporária, conversão e resultado
        ├── processing.js  # Payload ProcessingParams, validações e geometria de saída
        ├── history.js     # Histórico, downloads e exclusões
        └── ui.js          # Utilitários de interface e formatação
```

## Como executar

1. Suba a API (ver README, seção 6.5) com `SECRET_KEY` de pelo menos 32 caracteres no `.env`.
2. Na raiz do repositório, inicie o cliente com limites de upload compatíveis com os 10 MB da API:

```bash
php -d upload_max_filesize=11M -d post_max_size=12M -S 127.0.0.1:8080 -t frontend/public
```

3. Acesse `http://127.0.0.1:8080/`.

Requisitos: PHP 8.1+ com a extensão cURL habilitada.

### Variáveis de ambiente do cliente (opcionais)

| Variável | Padrão | Uso |
|---|---|---|
| `API_MODE` | `proxy` | `proxy`: o navegador chama `/api.php`, que repassa à API. `direct`: o navegador chama a API diretamente (exige CORS na API). |
| `API_INTERNAL_URL` | `http://127.0.0.1:8000` | Endereço da API visto pelo servidor PHP (modo `proxy`). |
| `API_PUBLIC_URL` | `http://127.0.0.1:8000` | Endereço da API visto pelo navegador (modo `direct`). |
| `MAX_UPLOAD_MB` | `10` | Limite exibido e validado no navegador; deve ser igual ao da API. |

Nenhum segredo (`DATABASE_URL`, `SECRET_KEY`) é lido ou exposto pelo cliente.

### Por que existe o `api.php`

A API não habilita CORS, então o navegador não pode chamá-la diretamente a partir de outra porta. O `api.php` mantém a comunicação na mesma origem do cliente e repassa a requisição à API, sem mudar o backend. Ele **não é um proxy aberto**: aceita só as rotas e os métodos do contrato, repassa apenas `Authorization` (formato Bearer), `Accept` e o corpo (JSON de até 64 KB ou o arquivo do campo `file`), e devolve só os cabeçalhos necessários (`Content-Type`, `Content-Disposition`, `WWW-Authenticate`).

Se o grupo preferir chamadas diretas, adicione `CORSMiddleware` à API permitindo a origem do cliente e use `API_MODE=direct`.

## Fluxo da interface

1. **Conta**: cadastro (`POST /auth/register`) ou login (`POST /auth/login`); o perfil vem de `GET /auth/me`.
2. **Seleção**: botão ou arrastar e soltar. O navegador confere extensão, tipo, assinatura do arquivo, tamanho (até `MAX_UPLOAD_MB`) e 40 megapixels antes do envio. A API valida novamente.
3. **Envio**: só após o clique em “Enviar imagem” (`POST /images`, `multipart/form-data`, campo `file`).
4. **Ajustes**: formato (JPEG/PNG/WebP), compressão (qualidade 1–95 com atalhos, WebP sem perdas), dimensões (manter, proporção predefinida com recorte central ou tamanho personalizado com “conter”/“preencher”) e ampliação.
5. **Prévia temporária**: gerada no navegador (canvas) a cada mudança, marcada como “Temporária · não salva”, com dimensões e tamanho **estimados**.
6. **Resultado definitivo**: `POST /images/{id}/conversions`; o painel passa a mostrar “Salvo no histórico”, com os dados reais devolvidos pela API (dimensões, tamanho, diferença percentual, que pode indicar aumento).
7. **Histórico**: `GET /images` + `GET /conversions`, com download do original e das versões, “Nova versão” a partir de um original e exclusões com confirmação.

Arquivos protegidos (prévia do resultado, miniaturas e downloads) são obtidos com `fetch` + Bearer e exibidos via object URL, revogado ao trocar de imagem ou sair.

## Sessão e segurança

- O token JWT fica em `sessionStorage` (apagado ao fechar a aba). Scripts executados na página podem lê-lo; por isso a página usa `Content-Security-Policy` sem scripts inline, todo texto dinâmico é inserido com `textContent` e o token nunca vai para URL, log ou mensagem. Um cookie `HttpOnly` exigiria mudança no backend.
- Resposta 401 em rota autenticada encerra a sessão uma única vez e volta à tela de login com aviso.
- O cliente só exibe recursos da conta autenticada; a API responde 404 para imagens/conversões de outra conta.

## Roteiro de teste manual

O passo a passo completo (instalação, configuração, roteiro detalhado com resultados esperados e problemas comuns) está em `docs/guia-execucao-e-testes.md`. Resumo:

1. Criar uma conta (testar também e-mail inválido, senha curta e e-mail repetido).
2. Sair e fazer login (testar também senha errada).
3. Enviar uma imagem pelo botão.
4. Enviar outra por arrastar e soltar.
5. Converter para outro formato.
6. Redimensionar para uma proporção predefinida.
7. Aplicar compressão (atalhos ou controle de qualidade).
8. Comparar original e resultado; alterar um parâmetro e ver a prévia voltar a “Temporária”.
9. Consultar o histórico.
10. Baixar o original e uma versão.
11. Sair e entrar novamente; conferir que os arquivos continuam disponíveis.
12. Com outra conta, conferir histórico vazio e que `GET /api/v1/images/{id}` de outra conta retorna 404.
13. Verificar em 360/390 px, 768 px, 1024 px e 1440 px.
