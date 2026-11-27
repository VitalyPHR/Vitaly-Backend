# Deploy do Vitaly na EC2

O workflow Vitaly release fica no backend. Push em main do backend ou notificação
do frontend após CI dispara a mesma fila. Os checks de Django e FastAPI rodam
em runners GitHub. Outro job testa e compila o frontend da main e gera um
artefato com os dois SHAs. Só o job de publicação usa o runner da EC2.

## Ativação

- Restringir o runner Linux de produção aos workflows confiáveis da main no
  GitHub, usando um grupo restrito. Nenhum CI de PR deve usar esse runner.
  Registrar a label vitaly-production e restringir o environment production
  à main. O runner precisa de acesso ao diretório de release e Docker na EC2.
  Dar acesso ao Docker equivale a acesso administrativo à máquina.
- Backend: configurar VITALY_FRONTEND_READ_TOKEN com Contents read do frontend
  e VITALY_GOOGLE_CLIENT_ID com o ID público do cliente web. Ativar primeiro
  VITALY_PACKAGE_ENABLED=true e verificar o artefato e os testes.
- Frontend: configurar VITALY_RELEASE_DISPATCH_TOKEN com autorização Contents
  write apenas no backend para repository_dispatch. Habilitar
  VITALY_DISPATCH_ENABLED=true.
- Na EC2, validar o projeto Compose backend, o overlay local compose.release.yml,
  o HTTPS e as variáveis no .env privado. Confirmar os volumes reais, espaço
  para backup e a versão do Django/Gunicorn. Settings privados, Nginx, TLS e
  credenciais permanecem no servidor.
- Habilitar VITALY_DEPLOY_ENABLED=true apenas após o ensaio inicial. Usar
  workflow_dispatch em main para o primeiro release e conferir login/API,
  migrações e contagem dos catálogos.

## Preservação e rollback

O script mantém o nome do projeto Compose, troca apenas os serviços de
aplicação, usa os volumes existentes e conserva código/imagens anteriores.
Faz dump privado local do PostgreSQL antes de migrate e verifica o site por
HTTPS. Se a verificação falhar, tenta restaurar os contêineres anteriores.
O rollback de código não reverte migrações. Teste a compatibilidade com o
código anterior e restauração do backup antes de uma migração irreversível.
Mantenha backup de PostgreSQL e dos objetos MinIO fora da EC2.

Os catálogos Anvisa e DDInter permanecem no banco. A atualização manual usa
import_anvisa_catalog seguida de import_ddinter_interactions. Não execute
docker compose down -v no ambiente de produção.

As versões aplicadas ficam em .deploy/versions. Use o overlay .deploy/active.yml
em operações manuais de Compose após a primeira publicação. Faça retenção
periódica de dumps, diretórios de releases e imagens fora da janela de deploy.
