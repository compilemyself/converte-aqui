# Arquitetura

O ConverteAqui é organizado em camadas para manter a interface, a comunicação HTTP, as regras de negócio, o processamento e a persistência com responsabilidades distintas. O MVC (Model–View–Controller) serve como referência para essa separação, sem representar uma implementação rígida do padrão: o MVC ajuda a localizar as responsabilidades principais, enquanto a arquitetura em camadas também contempla serviços e armazenamento de arquivos.

## Componentes

**View — cliente web.** A interface é desenvolvida em PHP, HTML, CSS e JavaScript. O PHP entrega a página e disponibiliza um proxy restrito em `frontend/public/api.php`. Os módulos JavaScript cuidam da sessão, dos formulários, do envio, da prévia, da comunicação com a API e da apresentação do histórico. O cliente não acessa diretamente o PostgreSQL nem o Supabase Storage.

**Controller — API REST.** A API utiliza FastAPI para receber as requisições, validar os dados, autenticar o usuário e coordenar cada operação. As rotas estão organizadas por recurso em `backend/app/api/v1/endpoints/`. As respostas são fornecidas em JSON, com códigos HTTP que indicam o resultado das operações.

**Model — dados e regras de negócio.** As entidades `User`, `Image` e `Conversion` são representadas por modelos SQLAlchemy. Os schemas Pydantic definem os dados aceitos e retornados pela API. Os serviços concentram o processamento das imagens e a comunicação com o armazenamento remoto.

**Persistência e arquivos.** O PostgreSQL armazena contas, metadados, parâmetros de conversão e relacionamentos. Os arquivos originais e convertidos ficam no bucket privado `converte-aqui`, no Supabase Storage. O banco mantém apenas os caminhos necessários para localizar cada objeto.

## Fluxo de uma conversão

1. O usuário cria uma conta ou entra com suas credenciais. A API valida a senha, gera um token JWT e o cliente utiliza esse token nas próximas requisições.
2. O usuário seleciona uma imagem JPG/JPEG, PNG ou WebP. O cliente faz verificações preliminares e envia o arquivo à rota autenticada `POST /api/v1/images`.
3. A API valida o conteúdo real, o formato e os limites do arquivo. Em seguida, envia o original ao Supabase Storage e registra seus metadados em `images`.
4. No editor, o usuário escolhe o formato de saída, o controle de qualidade e os ajustes de dimensão. O navegador gera uma prévia temporária com Canvas. O tamanho mostrado nessa etapa é uma estimativa, não o resultado final.
5. Ao confirmar, o cliente envia os parâmetros à rota `POST /api/v1/images/{image_id}/conversions`. A API verifica se a imagem pertence ao usuário autenticado, recupera o original do Storage e chama o serviço de processamento com Pillow.
6. O serviço produz o arquivo convertido em uma área temporária. A API envia o resultado ao bucket, grava os metadados e os parâmetros em `conversions` e devolve os dados da conversão em JSON.
7. O cliente