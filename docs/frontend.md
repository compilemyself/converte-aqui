# Cliente web

O cliente web do ConverteAqui utiliza PHP, HTML, CSS e JavaScript, com módulos ES nativos e sem etapa de compilação. A interface é servida por `frontend/public/index.php`, e os módulos JavaScript organizam a autenticação, as chamadas HTTP, a seleção de arquivos, os ajustes de conversão e o histórico.

## Como o cliente está organizado

O `index.php` apresenta a estrutura da página e injeta somente configurações públicas, como o modo de comunicação com a API e o limite de upload exibido. O arquivo `api.php` funciona como proxy HTTP: recebe chamadas do navegador, confere se a rota e o método fazem parte do contrato permitido e encaminha a solicitação à API FastAPI por cURL.

Os módulos JavaScript possuem responsabilidades separadas:

- `api.js` centraliza as requisições e o tratamento de erros.
- `auth.js` cuida da sessão e dos formulários de conta.
- `upload.js` valida preliminarmente o arquivo escolhido.
- `processing.js` monta os parâmetros, calcula a geometria da saída e cria a prévia no Canvas.
- `converter.js` coordena a tela de edição e o envio da conversão.
- `history.js` carrega originais e versões e oferece ações de download e exclusão.
- `app.js` inicializa a aplicação e controla a navegação entre as telas.
- `ui.js` reúne utilitários de apresentação.

## Comunicação com a API

O modo padrão de comunicação é `API_MODE=proxy`. Nesse modo, o navegador chama `api.php`, e o PHP encaminha a requisição para o endereço definido em `API_INTERNAL_URL` (por padrão, `http://127.0.0.1:8000`). O proxy não é aberto: aceita somente as rotas e os métodos previstos, repassa o token Bearer e os dados necessários e não expõe credenciais do banco ou do Supabase.

A API não habilita CORS no estado atual. Por isso, o modo `direct` só pode ser utilizado se o backend passar a permitir explicitamente a origem do cliente. Para a execução padrão, o proxy é o modo recomendado.

## Fluxo de uso

1. O usuário cria uma conta ou entra. O cliente recebe o JWT e consulta `/api/v1/auth/me` para carregar os dados da sessão.
2. O usuário seleciona uma imagem pelo botão ou arrastando o arquivo para a área indicada. O cliente faz verificações iniciais de formato e tamanho e apresenta uma prévia local. O envio só ocorre depois da confirmação.
3. A API valida novamente o conteúdo e os limites, armazena o original no bucket privado e registra os metadados no PostgreSQL.
4. Na tela Converter, o usuário define o formato de saída, o controle de qualidade e o redimensionamento. A prévia no navegador é atualizada conforme os ajustes, mas é identificada como temporária e não é salva.
5. Ao solicitar a conversão, o cliente envia os parâmetros à API. O backend recupera o original, processa a imagem com Pillow, armazena o resultado e grava os dados da conversão.
6. O cliente apresenta as informações reais do arquivo produzido e permite alternar entre a prévia e o resultado salvo.
7. Na tela Histórico, o usuário consulta os originais e suas versões, baixa arquivos, inicia uma nova versão a partir de um original ou exclui uma imagem e suas conversões.

## Opções de imagem

A aplicação trabalha com JPEG, PNG e WebP. Para JPEG e WebP com perdas, o usuário pode escolher a qualidade manualmente ou utilizar o modo PSNR. Nesse modo, define uma meta entre 20 e 50 dB e a API seleciona automaticamente a qualidade. Para WebP, também está disponível a opção sem perdas. PNG não utiliza o controle de qualidade apresentado para formatos com perdas.

No redimensionamento, é possível manter as dimensões, informar largura ou altura, definir ambas ou escolher uma proporção predefinida. As proporções disponíveis são 1:1, 4:3, 3:2, 16:9, 3:4, 2:3 e 9:16. Com dimensões personalizadas, o usuário pode conter a imagem dentro da área ou preencher a área com recorte central. Por padrão, imagens não são ampliadas; essa possibilidade pode ser habilitada pelo usuário.

A prévia utiliza Canvas e pode ter tamanho estimado ou reduzido para visualização. Diferenças entre o navegador e o Pillow, especialmente na codificação, fazem com que o tamanho estimado não seja uma garantia do tamanho final. No modo PSNR, a prévia é apenas ilustrativa: a escolha da qualidade e a medição acontecem no backend.

## Sessão e segurança

O token JWT é armazenado em `sessionStorage`, de modo que é descartado ao encerrar a aba. O JavaScript o utiliza no cabeçalho Bearer das chamadas autenticadas. Uma resposta `401` encerra a sessão e direciona o usuário de volta à tela de acesso.

Essa escolha mantém a sessão simples, mas significa que scripts executados na página poderiam ler o token. Para reduzir a superfície de risco, adotamos uma Content Security Policy sem scripts inline, inserimos textos dinâmicos por `textContent` e não colocamos o token em URLs, mensagens ou logs. O cliente também define cabeçalhos de segurança.

A API continua sendo responsável pela autenticação e por verificar a propriedade de cada imagem e conversão. Ocultar itens na interface não é considerado controle de acesso.

## Configuração e execução

Para executar o cliente localmente, são necessários PHP 8.1 ou superior e a extensão cURL habilitada. Na raiz do repositório, com a API em execução, inicie o servidor PHP:

```bash
php -d upload_max_filesize=11M -d post_max_size=12M -S 127.0.0.1:8080 -t frontend/public
```

Depois, acesse `http://127.0.0.1:8080/`. Os limites do PHP são um pouco maiores que o limite padrão de 10 MB da aplicação para acomodar o corpo da requisição multipart. O `frontend/Dockerfile` prepara uma imagem PHP 8.3 com Apache e a extensão cURL habilitada.

As principais variáveis opcionais do cliente são:

- `API_MODE`: `proxy` (padrão) ou `direct`, este último dependente de CORS habilitado na API.
- `API_INTERNAL_URL`: endereço da API acessível pelo processo PHP no modo proxy.
- `API_PUBLIC_URL`: endereço da API usado pelo navegador no modo direct.
- `MAX_UPLOAD_MB`: limite exibido e validado preliminarmente na interface; o backend sempre valida novamente.

O roteiro completo de execução e teste está em [`guia-execucao-e-testes.md`](guia-execucao-e-testes.md).