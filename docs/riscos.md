# Análise de riscos

Os riscos abaixo foram identificados no relatório técnico da entrega parcial e são revisados a cada etapa. Medidas ainda em desenvolvimento são requisitos, não capacidades concluídas.

## Segurança e integridade dos arquivos

**Arquivos inválidos ou maliciosos:** podem provocar bugs ou consumo excessivo de recursos. Para reduzir esse risco, serão validados o conteúdo real, o MIME type, a extensão, o tamanho e as dimensões dos arquivos, além da aplicação de limites para uploads. O envio de arquivos ainda não foi implementado, então esse risco passa a valer a partir dessa etapa; por ora, o banco já restringe os formatos a `jpeg`, `png` e `webp`.

**Acesso não autorizado a imagens:** a ausência de verificações adequadas pode permitir que usuários acessem arquivos de outras contas. O tratamento previsto consiste em implementar autenticação e verificar a propriedade dos arquivos em todas as operações. Enquanto isso não existe, as rotas de consulta de imagens ainda não exigem autenticação e não devem ser usadas com dados reais.

**Exposição de credenciais:** o armazenamento inadequado de credenciais pode comprometer contas e o banco de dados. O arquivo .env já está protegido contra inclusão no Git por meio do .gitignore (apenas o `.env.example` é versionado), o campo `storage_path` não é devolvido pela API e, no Supabase, o RLS está ativado nas três tabelas, sem políticas de acesso. Como a `DATABASE_URL` do banco compartilhado contém credenciais, ela deve ficar apenas no `.env` de cada integrante. Ainda serão implementados o armazenamento de senhas por hash e o uso de HTTPS em ambientes de implantação.

## Persistência e processamento

**Falhas na gravação de arquivos ou registros:** podem gerar inconsistências entre o sistema de arquivos e o PostgreSQL. Serão implementados tratamentos de exceções e mecanismos para coordenar as operações de persistência. A exclusão em cascata do banco remove apenas os registros das conversões; a remoção dos arquivos correspondentes em `storage/` deverá ser feita pela API.

**Perda de arquivos:** falhas de armazenamento ou exclusões acidentais podem comprometer imagens e resultados. Serão implementados tratamentos de erro para essas operações.

**Indisponibilidade do banco e dados inválidos:** uma conexão que não responde poderia deixar requisições presas, e uma falha de validação na API não deve resultar em registros incoerentes. A conexão com o banco tem limite de 5 segundos, e falhas de conexão viram respostas 503 em todas as rotas, o que foi verificado manualmente. Restrições `CHECK`, `UNIQUE` e chaves estrangeiras no PostgreSQL rejeitam valores inválidos, como uma qualidade fora do intervalo de 1 a 100. As validações na API virão com as rotas de escrita.

## Desenvolvimento e integração

**Diferenças entre ambientes de desenvolvimento:** configurações e dependências distintas entre os computadores dos desenvolvedores podem provocar falhas de execução. A configuração inicial do Docker Compose e o arquivo compartilhado de dependências já foram estabelecidos para facilitar a padronização dos ambientes. As migrações do banco de dados também serão versionadas com Alembic; até lá, o esquema é criado por scripts SQL, e alterações dependem de aplicá-los manualmente. O arquivo `requirements.txt` ainda não fixa as versões das dependências, o que pode gerar diferenças entre máquinas ao longo do tempo. O banco de desenvolvimento no Supabase é compartilhado entre os integrantes, e o Docker local segue disponível para experimentos.

**Integração e testes ainda incompletos:** o cliente PHP ainda não consome a API, então a integração ponta a ponta não foi exercitada, e os testes realizados até aqui são manuais, o que não protege contra regressões. A automação com pytest e os testes das operações POST, PUT e DELETE fazem parte da próxima etapa.