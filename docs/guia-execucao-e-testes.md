# Guia de execução e testes — ConverteAqui

Passo a passo para colocar o ConverteAqui para funcionar no Windows (PowerShell) e testar o produto pela interface. Os comandos de Linux/macOS estão no `README.md`.

O sistema tem três partes, que precisam estar no ar ao mesmo tempo:

| Parte | Endereço | Terminal |
|---|---|---|
| Banco PostgreSQL | Docker local (`localhost:5432`) ou Supabase | — |
| API FastAPI | `http://127.0.0.1:8000` | Terminal 1 |
| Cliente PHP | `http://127.0.0.1:8080` | Terminal 2 |

O navegador acessa só o cliente PHP. As chamadas à API passam por `frontend/public/api.php`, porque a API não habilita CORS.

---

## 1. Pré-requisitos

| Programa | Versão | Como conferir |
|---|---|---|
| Git | qualquer recente | `git --version` |
| Python | 3.12 ou superior | `py --version` |
| PHP | 8.1 ou superior, **com cURL** | `php -v` e `php -m` (deve listar `curl`) |
| PostgreSQL | Docker Desktop **ou** acesso ao Supabase do grupo | `docker --version` |

### 1.1. Instalar o PHP (se `php -v` não funcionar)

```powershell
winget install --id PHP.PHP.8.4 --exact
```

Feche e abra o PowerShell (o `PATH` muda). O PHP do winget vem **sem `php.ini`**, então a extensão cURL fica desligada. Crie o `php.ini` assim:

```powershell
$phpDir = Split-Path (Get-Command php).Source
$ini = Get-Content "$phpDir\php.ini-development"
$ini = $ini -replace '^;\s*extension_dir = "ext"', "extension_dir = `"$phpDir\ext`""
$ini = $ini -replace '^;extension=curl', 'extension=curl'
$ini = $ini -replace '^;extension=openssl', 'extension=openssl'
$ini = $ini -replace '^upload_max_filesize = .*', 'upload_max_filesize = 11M'
$ini = $ini -replace '^post_max_size = .*', 'post_max_size = 12M'
[IO.File]::WriteAllLines("$phpDir\php.ini", $ini)
```

Confira:

```powershell
php -m | Select-String curl
```

Deve aparecer `curl`. Os limites de 11M/12M permitem o upload de até 10 MB que a API aceita.

---

## 2. Obter o código

```powershell
git clone https://github.com/compilemyself/converte-aqui.git
cd converte-aqui
git switch feature/frontend   # ou a branch em que o frontend estiver
```

---

## 3. Configurar o `.env`

```powershell
Copy-Item .env.example .env
```

Edite o `.env` e preencha:

- **`DATABASE_URL`**: banco local (Docker) ou Supabase (ver comentários no próprio arquivo).
- **`SECRET_KEY`**: obrigatória, com **no mínimo 32 caracteres**. Sem ela, cadastro e login respondem 503. Para gerar uma:

```powershell
py -c "import secrets; print(secrets.token_urlsafe(48))"
```

O `.env` não vai para o Git. Nunca coloque esses valores no frontend.

---

## 4. Preparar o banco

### Opção A — Docker (local)

```powershell
docker compose up -d db
Get-Content backend/sql/001_criar_tabelas.sql | docker compose exec -T db psql -U imgcvsr -d img_conversor
Get-Content backend/sql/002_dados_teste.sql | docker compose exec -T db psql -U imgcvsr -d img_conversor
Get-Content backend/sql/003_conversion_params.sql | docker compose exec -T db psql -U imgcvsr -d img_conversor
```

### Opção B — Supabase (banco compartilhado do grupo)

No SQL Editor do painel, execute, nesta ordem, o conteúdo de `001_criar_tabelas.sql`, `002_dados_teste.sql` e `003_conversion_params.sql` (só o que ainda não foi aplicado no banco do grupo).

> **Atenção ao `003`:** sem a coluna `params` em `conversions`, toda conversão falha com erro 500.
>
> A conta de demonstração do `002` tem imagens **fictícias**, cujos arquivos não existem no `storage/`. No histórico dela, miniaturas e downloads dessas imagens mostram "Arquivo original não encontrado". Para a demonstração, **crie uma conta nova**.

---

## 5. Subir a API (Terminal 1)

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- `pytest` deve terminar com **45 passed** (os testes usam SQLite em memória e não tocam no banco real).
- Confira `http://127.0.0.1:8000/api/v1/health`. Deve responder `{"status":"ok", ... "database":"ok"}`. Se `database` vier `indisponivel`, revise o passo 4 e o `DATABASE_URL`.

Deixe este terminal aberto.

---

## 6. Subir o cliente PHP (Terminal 2)

Na **raiz** do repositório:

```powershell
php -S 127.0.0.1:8080 -t frontend/public
```

Se você não criou o `php.ini` do passo 1.1 com os limites de upload, use:

```powershell
php -d upload_max_filesize=11M -d post_max_size=12M -S 127.0.0.1:8080 -t frontend/public
```

Abra `http://127.0.0.1:8080/` no navegador. Deve aparecer a tela "Suas imagens no tamanho certo." com o formulário Entrar/Criar conta.

### Teste rápido da ligação cliente → API

```powershell
Invoke-RestMethod "http://127.0.0.1:8080/api.php?r=/api/v1/health"
```

Deve mostrar `status ok` e `database ok`. Se der erro, veja a seção 9.

---

## 7. Roteiro de teste pela interface

Tenha à mão duas ou três imagens: um **JPG grande** (foto), um **PNG com transparência** e, para os testes de erro, um arquivo **.gif** e um arquivo de texto renomeado para `.png`.

| # | Ação | Resultado esperado |
|---|---|---|
| 1 | **Criar conta**: aba "Criar conta", envie primeiro com campos vazios, e-mail inválido e senha com menos de 8 caracteres; depois preencha corretamente. | Mensagens de erro ao lado de cada campo; com dados válidos, entra direto e mostra "Olá, Nome!". |
| 2 | Tente criar outra conta com o **mesmo e-mail**. | "Este e-mail já está cadastrado. Tente entrar." |
| 3 | **Sair** e **fazer login** (teste também uma senha errada). | Senha errada: "E-mail ou senha inválidos."; senha certa: volta à tela Converter. |
| 4 | **Upload pelo botão**: clique na área tracejada e escolha o JPG. | Aparece a pré-visualização local com formato, dimensões e tamanho, e o aviso "ainda não foi enviada". |
| 5 | Clique em **Enviar imagem**. | Aviso "Imagem enviada e salva na sua conta"; abre a tela com Original × Prévia e o painel Ajustes. |
| 6 | Clique em **Nova imagem** e **arraste o PNG** para a área tracejada. | A borda fica azul ao arrastar; ao soltar, mostra a pré-visualização. Envie. |
| 7 | **Erros de arquivo**: arraste o `.gif`, o texto renomeado e (se tiver) um arquivo acima de 10 MB. | Mensagens: formato não aceito / conteúdo não corresponde a uma imagem / excede o limite de 10 MB. Nada é enviado. |
| 8 | **Outro formato**: em Formato de saída escolha PNG ou WebP. | A prévia muda para "Temporária · não salva", com tamanho **estimado**. Com PNG, a qualidade fica desativada, com explicação. |
| 9 | **Proporção**: Dimensões → Proporção → 16:9 (ou 1:1), tamanho 1280. | Aviso de recorte central; "Saída prevista" mostra, por exemplo, 1280 × 720 px. |
| 10 | **Compressão**: clique em "Leve" ou "Máxima redução", ou mova o controle. | O número da qualidade e o tamanho estimado mudam. |
| 11 | Abra **"Ver dados enviados à API"**. | JSON com exatamente os parâmetros escolhidos (sem `width`/`height` junto com `aspect_ratio`). |
| 12 | Clique em **Converter imagem**. | O painel da direita vira "Resultado · Salvo no histórico" (borda verde) e o card de resultado mostra formato, dimensões, tamanhos e diferença (% menor ou % maior). |
| 13 | **Comparar**: mude um parâmetro qualquer. | O painel volta para "Prévia · Temporária" e avisa que os parâmetros mudaram; os botões "Prévia / Resultado salvo" alternam entre os dois. |
| 14 | **Personalizado**: só largura = 600. Depois largura 600 + altura 600 e "Preencher". | Com um lado só, "Encaixe" fica desativado e a proporção é mantida; com os dois, Conter/Preencher ficam ativos. |
| 15 | **Baixar imagem** no card de resultado. | Baixa `nome-convertida.ext`. |
| 16 | Vá em **Histórico**. | Lista os originais com miniatura e as versões convertidas, cada uma com formato, dimensões, tamanho, diferença e data. |
| 17 | **Baixar o original** e **uma versão** pelo histórico. | Os arquivos baixam com o nome correto. |
| 18 | **Nova versão** em um original do histórico. | Abre a tela Converter já com essa imagem carregada. |
| 19 | **Excluir** uma versão e depois uma imagem. | Aparece uma janela de confirmação; ao confirmar, o item some. Excluir a imagem remove também as versões dela. |
| 20 | **Sair e entrar novamente** com a mesma conta → Histórico. | Os arquivos continuam lá. |
| 21 | **Outra conta**: saia, crie a conta B e abra o Histórico. | "Nenhuma imagem ainda" (estado vazio). A conta B não vê nada da conta A. |
| 22 | **Acesso a recurso de outra conta** (ver 7.1). | A API responde **404**; nada da conta A é exibido nem baixado. |
| 23 | **Responsividade** (ver 7.2). | Sem rolagem horizontal; controles em coluna no celular. |

### 7.1. Confirmar que o acesso a outra conta é negado

1. Logado como **A**, abra o Histórico e anote um número de imagem. Para vê-lo, use o botão "Original" com o DevTools aberto (F12 → aba Rede): a URL contém `/api/v1/images/<número>/download`.
2. Saia e entre como **B**.
3. Abra o console do navegador (F12 → Console) e execute, trocando `1` pelo número anotado:

```js
const token = sessionStorage.getItem('converteaqui.session');
for (const rota of ['/api/v1/images/1', '/api/v1/images/1/download']) {
  const r = await fetch('/api.php?r=' + encodeURIComponent(rota), { headers: { Authorization: 'Bearer ' + token } });
  console.log(rota, r.status);
}
```

Resultado esperado: **404** nas duas rotas. Sem token, `fetch('/api.php?r=' + encodeURIComponent('/api/v1/images'))` responde **401**.

### 7.2. Testar a responsividade

F12 → ícone de celular/tablet (Ctrl+Shift+M) e teste as larguras 360, 390, 768, 1024 e 1440 px nas telas Entrar, Converter (com resultado) e Histórico. Não deve haver rolagem horizontal. No celular, o cabeçalho mostra só o símbolo da marca e os ícones.

### 7.3. Sessão expirada (opcional)

O token vale `ACCESS_TOKEN_EXPIRE_MINUTES` (padrão 60). Para testar rápido, ponha `ACCESS_TOKEN_EXPIRE_MINUTES=1` no `.env`, reinicie a API, entre, espere 1 minuto e clique em algo (por exemplo, Atualizar no Histórico). Deve voltar à tela de login com "Sua sessão expirou. Entre novamente para continuar." Depois, restaure o valor.

---

## 8. Checklist para a demonstração

- [ ] API respondendo em `/api/v1/health` com `database: ok`.
- [ ] Cliente abrindo em `http://127.0.0.1:8080/`.
- [ ] Conta nova criada (não usar a conta de demonstração do seed).
- [ ] Um JPG grande e um PNG com transparência à mão.
- [ ] Fluxo: criar conta → enviar (botão e arrastar) → ajustar → comparar → converter → histórico → baixar → sair/entrar → conferir arquivos.

---

## 9. Problemas comuns

| Sintoma | Causa provável | Solução |
|---|---|---|
| "A API não respondeu. Verifique se o servidor da API está em execução." | A API (Terminal 1) não está no ar ou está em outra porta. | Suba o `uvicorn` na porta 8000. Se usar outro endereço, inicie o PHP com `$env:API_INTERNAL_URL = "http://127.0.0.1:PORTA"` antes do `php -S`. |
| "Extensão cURL do PHP não habilitada no servidor do cliente." | PHP sem `php.ini` ou com `extension=curl` comentado. | Refaça o passo 1.1 e reinicie o `php -S`. |
| "Autenticação não configurada no servidor." (503) | `SECRET_KEY` vazia ou com menos de 32 caracteres. | Gere uma (passo 3) e reinicie a API. |
| "Banco de dados indisponível" (503) | PostgreSQL fora do ar ou `DATABASE_URL` errado. | Confira o Docker/Supabase e o `.env`. |
| Erro 500 ao converter | Falta a coluna `params` (script `003`). | Execute `backend/sql/003_conversion_params.sql`. |
| "O arquivo excede o limite permitido." com arquivo menor que 10 MB | Limites do PHP (padrão de 2 MB/8 MB). | Use o `php.ini` do passo 1.1 ou os parâmetros `-d` do passo 6. |
| "Informe um e-mail válido." para e-mails `@algo.test` / `.local` | A API recusa domínios reservados. | Use um domínio comum (por exemplo, `@example.com`). |
| Página sem estilos ou desatualizada após mudanças | Cache do navegador. | Ctrl+F5. |
| Porta 8000 ou 8080 ocupada | Outro programa usando a porta. | Use outra porta (`--port 8001` / `php -S 127.0.0.1:8081 ...`) e ajuste `API_INTERNAL_URL` se mudar a da API. |
| Miniatura não aparece / "Arquivo original não encontrado" | Registro do seed sem arquivo real em `storage/`. | Normal na conta de demonstração; use uma conta nova. |

---

## 10. Encerrar

Ctrl+C nos dois terminais. Se usou Docker: `docker compose stop` (evite `docker compose down -v`, que apaga os dados).
