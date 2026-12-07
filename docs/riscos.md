# Segurança, integridade e riscos

Este documento reúne as medidas de segurança e integridade já implementadas no ConverteAqui, além das limitações que devem ser consideradas durante o desenvolvimento e a operação. Nenhuma aplicação elimina todos os riscos; o objetivo é reduzir os mais relevantes e explicitar as dependências externas e os pontos que ainda podem evoluir.

## Autenticação e acesso aos dados

As senhas são armazenadas exclusivamente como hashes gerados com Argon2. A autenticação utiliza tokens JWT assinados com uma `SECRET_KEY` configurada no ambiente do backend. As rotas de imagens e conversões identificam o usuário pelo token e filtram as consultas conforme a propriedade de cada recurso. Quando um recurso pertence a outra conta, a API responde com `404`, evitando revelar sua existência.

No cliente, o token é mantido em `sessionStorage`, sendo descartado ao encerrar a aba. Essa solução é simples, mas permite que scripts executados na página acessem o token. Para reduzir essa exposição, configuramos uma Content Security Policy sem scripts inline, utilizamos `textContent` para inserir textos dinâmicos e evitamos incluir credenciais em URLs, mensagens ou logs. A adoção de cookies `HttpOnly` exigiria alterações coordenadas no cliente e no backend.

O Row Level Security (RLS) está habilitado nas tabelas do Supabase, sem políticas de acesso público, e o bucket `converte-aqui` permanece privado. A chave de serviço não é disponibilizada ao navegador: as operações de armazenamento passam pelo backend, que verifica a propriedade do caminho antes de recuperar ou excluir objetos. As credenciais do PostgreSQL e do Supabase são mantidas em variáveis de ambiente, fora do controle de versão.

## Validação de imagens e processamento

A validação não depende apenas da extensão informada pelo navegador. O backend verifica o conteúdo real dos arquivos, aceita JPEG, PNG e WebP, rejeita arquivos inválidos ou animados e aplica limites de tamanho e quantidade de pixels. As dimensões finais também são limitadas a 8000 pixels por lado e 16 megapixels. Essas restrições reduzem o risco de arquivos malformados ou excessivamente grandes consumirem recursos de maneira inesperada.

O processamento utiliza arquivos temporários, removidos ao final da operação. Também limitamos a quantidade de processamentos simultâneos por processo da API. Quando o limite é atingido, novas solicitações recebem `503` e podem ser tentadas novamente.

## Limitação de requisições

Implementamos um limitador de requisições em memória para reduzir tentativas excessivas de autenticação, uploads e conversões. Os limites atuais são aplicados por janela de tempo e identificador.

Como o estado do limitador permanece na memória do processo, ele é reiniciado quando a aplicação reinicia e não é compartilhado entre diferentes instâncias da API. Em uma implantação com múltiplas instâncias, seria necessário utilizar um mecanismo centralizado para manter os limites consistentes.

## Integridade entre banco de dados e Storage

O PostgreSQL aplica restrições de unicidade, formato, valores positivos, intervalos e chaves estrangeiras. Essas regras complementam a validação dos schemas Pydantic e ajudam a impedir que dados fora dos critérios definidos sejam persistidos no banco.

O PostgreSQL e o Supabase Storage são serviços distintos. Portanto, operações que modificam ambos não fazem parte de uma única transação distribuída. Nos processos de upload e conversão, o objeto remoto é removido caso a gravação do registro no banco falhe. Nas exclusões, utilizamos cópias temporárias dos objetos antes da remoção e tentamos restaurá-los caso ocorra uma falha no banco ou no Storage. Essas medidas compensatórias reduzem a possibilidade de inconsistências, mas uma falha simultânea durante a recuperação ainda pode exigir verificação manual dos registros e arquivos.

A API limita o tempo de conexão com o PostgreSQL a cinco segundos e converte falhas de conexão em respostas `503`. A rota `/api/v1/health` executa uma consulta simples ao banco para identificar indisponibilidades. Essa verificação não contempla, por si só, todos os recursos do Supabase Storage.

## Ambiente e manutenção

Mantemos scripts SQL versionados para criação e inserção de dados no esquema. As alterações ainda precisam ser aplicadas de maneira controlada em cada ambiente. Embora Alembic esteja entre as dependências do projeto, a adoção de migrações automatizadas ainda não foi concluída. Além disso, nem todas as versões das dependências estão fixadas no `requirements.txt`, o que pode gerar diferenças entre ambientes ao longo do tempo.

Desenvolvemos testes automatizados para o processamento de imagens, os parâmetros de conversão, o cálculo de PSNR, a autenticação, o controle de requisições, o armazenamento e o fluxo de operações autenticadas. Mesmo com essa cobertura, testes manuais de integração continuam importantes após alterações no cliente, na API ou na configuração do Supabase.

A disponibilidade e a recuperação dos dados também dependem das configurações e dos recursos oferecidos pelo Supabase. O projeto não implementa uma rotina própria de backup, retenção ou restauração de arquivos. Portanto, essas capacidades não devem ser consideradas garantidas pela aplicação.