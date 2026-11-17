# Contrato da API REST

Prefixo: `/api/v1`. JSON é o formato principal; o envio de arquivos usará `multipart/form-data`. Com a API em execução, a documentação interativa fica em `/docs` (Swagger UI) e `/redoc`.

## Rotas existentes

| Método | Rota | Estado |
|---|---|---|
| GET | `/` | Implementada: informações básicas da API |
| GET | `/api/v1/health` | Implementada: verifica se a API responde e se o PostgreSQL está acessível |
| GET | `/api/v1/images` | Implementada: lista as imagens cadastradas (ainda sem autenticação) |
| GET | `/api/v1/images/{image_id}` | Implementada: consulta uma imagem; retorna 404 se não existir |

### Exemplos de resposta

`GET /api/v1/health` com a API conectada ao banco (`200`):

```json
{
  "status": "ok",
  "service": "converteaqui-api",
  "database": "ok"
}
```

`GET /api/v1/health` com o banco indisponível (`503`):

```json
{
  "status": "erro",
  "service": "converteaqui-api",
  "database": "indisponivel"
}
```

`GET /api/v1/images/1` (`200`):

```json
{
  "id": 1,
  "user_id": 1,
  "original_filename": "paisagem.jpg",
  "format": "jpeg",
  "mime_type": "image/jpeg",
  "size_bytes": 2457600,
  "width": 4000,
  "height": 3000,
  "uploaded_at": "2026-11-13T03:15:19.793955Z"
}
```

O campo `storage_path` existe no banco, mas não é devolvido pela API, para não expor a estrutura interna de diretórios do servidor. `uploaded_at` segue o formato ISO 8601.

`GET /api/v1/images/99`, imagem inexistente (`404`):

```json
{
  "detail": "Imagem não encontrada"
}
```

Nas demais rotas que dependem do banco, uma falha de conexão é convertida em `503` com `{"detail": "Banco de dados indisponível"}`. A conexão tem limite de 5 segundos.

## Rotas planejadas

### Autenticação e conta
| Método | Rota | Finalidade |
|---|---|---|
| POST | `/api/v1/auth/register` | Criar conta |
| POST | `/api/v1/auth/login` | Autenticar e obter credencial de acesso |
| GET | `/api/v1/users/me` | Consultar conta autenticada |
| PUT | `/api/v1/users/me` | Atualizar dados da conta |

### Imagens

| Método | Rota | Finalidade |
|---|---|---|
| POST | `/api/v1/images` | Enviar e cadastrar imagem (`multipart/form-data`) |
| GET | `/api/v1/images` | Listar imagens da conta autenticada (hoje lista todas, sem autenticação) |
| GET | `/api/v1/images/{image_id}` | Consultar imagem |
| PUT | `/api/v1/images/{image_id}` | Atualizar metadados editáveis |
| DELETE | `/api/v1/images/{image_id}` | Excluir imagem e conversões associadas |

### Conversões e histórico

| Método | Rota | Finalidade |
|---|---|---|
| POST | `/api/v1/images/{image_id}/conversions` | Criar conversão/compressão/redimensionamento |
| GET | `/api/v1/conversions` | Listar histórico da conta autenticada |
| GET | `/api/v1/conversions/{conversion_id}` | Consultar detalhes da conversão |

## Exemplo de parâmetros de conversão

```json
{
  "output_format": "webp",
  "quality": 75,
  "width": 1920,
  "height": 1080,
  "resize_mode": "contain"
}
```

Os valores são uma proposta inicial e serão validados nos schemas da API:

| Parâmetro | Valores aceitos |
|---|---|
| `output_format` | `jpeg`, `png`, `webp` |
| `quality` | 1 a 100 (conforme o formato) |
| `width` e `height` | Inteiros positivos (gravados como `target_width` e `target_height`) |
| `resize_mode` | `contain`, `cover`, `stretch` (ver `database.md`) |

As proporções predefinidas previstas na interface são 1:1, 4:5, 16:9 e 9:16, além de proporção personalizada, que exige validar largura, altura e razão. Formato, qualidade, dimensões e `resize_mode` também são restringidos pelo banco, como segunda barreira de validação.

## Testes realizados

Os testes desta etapa foram manuais, pela documentação interativa (`/docs`), com a API local conectada ao PostgreSQL no Supabase e os dados de `002_dados_teste.sql`.

| Requisição | Situação testada | Resultado esperado | Resultado obtido |
|---|---|---|---|
| `GET /api/v1/health` | API e banco disponíveis | `200`, `database: "ok"` | `200`, `database: "ok"` |
| `GET /api/v1/images` | Listagem das imagens cadastradas | `200`, lista com as duas imagens de teste | `200`, `paisagem.jpg` e `logo.png` |
| `GET /api/v1/images/1` | Imagem existente | `200`, dados da imagem | `200`, dados de `paisagem.jpg` |
| `GET /api/v1/images/99` | Imagem inexistente | `404`, mensagem de erro | `404`, "Imagem não encontrada" |
| `GET /api/v1/health` | Banco indisponível | `503`, `database: "indisponivel"` | `503`, `database: "indisponivel"` |

Para reproduzir o último caso, basta tornar o banco inacessível para a API (por exemplo, `docker compose stop db` no ambiente local, ou uma `DATABASE_URL` que aponte para um servidor inacessível) e chamar a rota de saúde. Também é possível testar com `curl`, por exemplo `curl -i http://127.0.0.1:8000/api/v1/health`.

A automação com pytest (já listado nas dependências) e os testes das operações POST, PUT e DELETE fazem parte da próxima etapa.