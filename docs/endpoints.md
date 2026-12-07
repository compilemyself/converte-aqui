# API REST

A API do ConverteAqui foi desenvolvida com FastAPI. Seu prefixo de recursos é `/api/v1`, e JSON é o formato principal de comunicação. O envio de arquivos utiliza `multipart/form-data`.

Durante o desenvolvimento, a documentação interativa fica disponível em `/docs` (Swagger UI) e `/redoc` (ReDoc). Quando `ENVIRONMENT=production`, essas páginas e o endpoint OpenAPI são desabilitados.

## Autenticação

As rotas protegidas recebem o token JWT no cabeçalho `Authorization`, no formato `Bearer <token>`. Cadastro e login retornam `access_token` e `token_type`. O token tem validade definida por `ACCESS_TOKEN_EXPIRE_MINUTES` (60 minutos por padrão).

- `POST /api/v1/auth/register`: cria uma conta e retorna um token. O corpo recebe `name`, `email` e `password`; a senha deve ter entre 8 e 128 caracteres.
- `POST /api/v1/auth/login`: valida e-mail e senha e retorna um token.
- `GET /api/v1/auth/me`: retorna os dados da conta associada ao token.

A API armazena somente o hash Argon2 da senha. Os e-mails são normalizados e não podem se repetir; uma tentativa de cadastro com endereço já utilizado responde `409`.

## Imagens

- `POST /api/v1/images`: envia um arquivo no campo `file` usando `multipart/form-data`. A API valida o conteúdo real, aceita JPEG, PNG e WebP, rejeita imagens animadas e aplica os limites de tamanho e dimensões. O registro é associado ao usuário autenticado.
- `GET /api/v1/images`: lista os originais da conta autenticada.
- `GET /api/v1/images/{image_id}`: retorna os metadados de uma imagem e as conversões associadas.
- `PUT /api/v1/images/{image_id}`: renomeia o registro. O corpo recebe `name`.
- `DELETE /api/v1/images/{image_id}`: exclui o original, suas conversões e os objetos correspondentes no bucket.
- `GET /api/v1/images/{image_id}/download`: recupera o arquivo original para download.

As respostas de imagem apresentam nome, formato, tipo MIME, tamanho, dimensões, data de envio e URL autenticada de download. O campo `storage_path` não é retornado, pois representa um detalhe interno de armazenamento.

## Conversões e histórico

- `POST /api/v1/images/{image_id}/conversions`: processa uma imagem existente com os parâmetros enviados em JSON e registra uma nova conversão.
- `GET /api/v1/conversions`: lista as conversões pertencentes à conta autenticada.
- `GET /api/v1/conversions/{conversion_id}`: consulta os dados de uma conversão.
- `DELETE /api/v1/conversions/{conversion_id}`: exclui uma versão convertida, mantendo o original.
- `GET /api/v1/conversions/{conversion_id}/download`: recupera o arquivo convertido.

## Parâmetros de processamento

A API recebe um objeto `ProcessingParams`. Exemplo de conversão manual para WebP com redimensionamento:

```json
{
  "output_format": "webp",
  "quality": 75,
  "quality_mode": "manual",
  "lossless": false,
  "aspect_ratio": "4:3",
  "reference_dimension": "width",
  "reference_size": 1600,
  "allow_upscale": false
}
```

Também é possível informar dimensões personalizadas:

```json
{
  "output_format": "jpeg",
  "quality": 80,
  "quality_mode": "manual",
  "width": 1280,
  "height": 720,
  "fit": "contain",
  "allow_upscale": false
}
```

Os principais campos são:

- `output_format`: `jpeg`, `png` ou `webp`.
- `quality`: qualidade manual de 1 a 95; o padrão é 80. Não tem efeito para PNG nem para WebP sem perdas.
- `quality_mode`: `manual` ou `psnr`.
- `psnr_target_db`: meta mínima de PSNR, entre 20 e 50 dB; obrigatória no modo `psnr`.
- `lossless`: habilita WebP sem perdas. É ignorado para formatos que não oferecem essa opção.
- `width` e `height`: dimensões personalizadas, informadas individualmente ou em conjunto, entre 1 e 8000 pixels.
- `fit`: `contain` ou `cover`, utilizado quando largura e altura são informadas. `contain` mantém a imagem inteira dentro da área; `cover` preenche a área com recorte central.
- `aspect_ratio`: proporção predefinida (`1:1`, `4:3`, `3:2`, `16:9`, `3:4`, `2:3` ou `9:16`).
- `reference_dimension` e `reference_size`: definem qual lado e tamanho serão usados como referência ao aplicar uma proporção.
- `allow_upscale`: permite ampliar imagens menores que as dimensões solicitadas. Por padrão, a ampliação não é permitida.

Os campos `aspect_ratio` e `width` ou `height` não podem ser combinados. Quando uma proporção é informada, o serviço aplica recorte central. Quando apenas uma dimensão personalizada é informada, a outra é calculada para manter a proporção original.

## Controle de qualidade por PSNR

Além do ajuste manual, a API oferece o modo `psnr` para JPEG e WebP com perdas. Nesse modo, o usuário define uma meta em decibéis, e a API procura automaticamente uma qualidade que alcance esse valor. O algoritmo testa diferentes níveis de qualidade e seleciona o arquivo de menor tamanho que atende à meta. Se nenhum nível disponível alcançar o alvo, utiliza a qualidade máxima suportada (95) e informa `psnr_target_met: false`.

O PSNR também é calculado e retornado para resultados JPEG e WebP com perdas no modo manual. PNG e WebP sem perdas não utilizam esse controle.

A métrica é calculada entre a imagem preparada para gravação e a imagem reconstruída a partir do arquivo codificado. Portanto, avalia a diferença introduzida pela codificação, mas não substitui uma avaliação visual.

As respostas de conversão incluem, entre outros dados, o formato, a qualidade efetiva, as dimensões finais, o tamanho em bytes, a data, a URL de download e os campos de PSNR (`quality_mode`, `psnr_db`, `psnr_exact_match`, `psnr_target_db` e `psnr_target_met`). O conjunto dos parâmetros também é persistido em `conversions.params`.

## Monitoramento

- `GET /`: retorna informações básicas da API.
- `GET /api/v1/health`: executa uma consulta simples ao PostgreSQL para confirmar que o banco está acessível. Retorna `200` quando a API e o banco respondem; se a conexão falha, retorna `503`.

A rota de saúde verifica a disponibilidade do banco, mas não substitui os testes das operações de armazenamento e processamento.

## Respostas de erro

A API utiliza códigos HTTP para indicar condições que podem ser tratadas pelo cliente:

- `400`: requisição malformada.
- `401`: token ausente, inválido ou expirado, ou credenciais de login incorretas.
- `404`: imagem ou conversão inexistente ou que não pertence ao usuário autenticado.
- `409`: e-mail já cadastrado ou referência de armazenamento que exige tratamento específico.
- `413`: arquivo acima do limite ou imagem acima do limite de pixels.
- `415`: formato de imagem não aceito.
- `422`: arquivo inválido ou parâmetros incompatíveis.
- `429`: excesso de solicitações dentro da janela de controle.
- `503`: banco ou armazenamento indisponível, autenticação sem configuração ou processamento temporariamente ocupado.

## Testes

O projeto inclui uma coleção do Postman em [`postman/converte-aqui.postman_collection.json`](https://github.com/compilemyself/converte-aqui/blob/main/docs/postman/converte-aqui.postman_collection.json), com requisições de autenticação, imagens, conversões, downloads, exclusões e monitoramento.

Também foram implementados testes automatizados com pytest para validação de parâmetros, processamento, PSNR, autenticação, limitação de requisições, armazenamento e fluxo autenticado da API.