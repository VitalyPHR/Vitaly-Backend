# Vitaly — Monorepo Backend & IA


Repositório Oficial dos Serviços de Backend (Django) e Inteligência Artificial (FastAPI) do Projeto **Vitaly**.

---

## 🏛️ Arquitetura de Serviços & Rotas

A aplicação utiliza o **Traefik** como API Gateway e Reverse Proxy nas portas **80 (HTTP)** e **443 (HTTPS)** com suporte a SSL local. O tráfego HTTP é redirecionado automaticamente para HTTPS.

| Serviço | Endereço Interno | Rota Pública (Traefik Gateway) | Descrição |
| :--- | :--- | :--- | :--- |
| **API Gateway** | `traefik:80 / 443` | `https://localhost` | Ponto de entrada único e seguro da aplicação |
| **Core Service** | `backend:8000` | `https://localhost/` | API Principal em Django (Autenticação, Prontuário, Exames) |
| **AI Service** | `ia:8001` | `https://localhost/api/v1/ai/` | Microsserviço de IA em FastAPI (OCR e Chatbot) |
| **Traefik Dashboard** | `traefik:8080` | `http://localhost:8080` | Painel visual de rotas e conexões do Gateway |
| **MinIO Console** | `minio:9001` | `http://localhost:9001` | Console Web do Storage S3 local |

---

## 🚀 Como Rodar a Aplicação

### 📋 Requisitos Prévios
O MinIO e seu cliente `mc` são compilados pelo Compose a partir de versões fixas dos repositórios oficiais, usando `docker/minio/Dockerfile`, pois as imagens publicadas ficaram indisponíveis. O primeiro `make build` precisa de acesso ao GitHub e às dependências Go e pode demorar alguns minutos; não é necessário instalar Go na máquina.

* **Docker** e **Docker Compose** instalados na máquina.
* **`mkcert`** para geração de certificados SSL válidos no ambiente local:
  * **Linux (Ubuntu/Debian/Codespace):** `sudo apt update`
  * **Linux (Ubuntu/Debian/Codespace):** `sudo apt install -y mkcert libnss3-tools`
  * **macOS:** `brew install mkcert`
  * **Windows:** `choco install mkcert` ou `scoop install mkcert`
* **`make`** (opcional, mas recomendado para executar comandos simplificados).

---

### 1️⃣ Configuração de Variáveis de Ambiente
Faça uma cópia do arquivo `.env.example` e renomeie para `.env`:

```bash
cp .env.example .env

```

> [!WARNING]
> O arquivo `.env` original jamais deve ir para um commit! O arquivo `.gitignore` já está configurado para protegê-lo.

#### Configurar o token interno da IA

Antes de executar `make build`, preencha `AI_INTERNAL_TOKEN` no `.env`. Esse token autentica a comunicação entre Django e FastAPI e deve ter pelo menos **32 caracteres**, inclusive no modo simulado (`AI_MODE=mock`). Ele é gerado localmente e não é uma chave de API de provedor.

Com Python instalado, execute na raiz do projeto (PowerShell, Bash ou terminal equivalente):

```bash
python -c "from pathlib import Path; import re, secrets; p = Path('.env'); text = p.read_text(encoding='utf-8'); text = re.sub(r'(?m)^AI_INTERNAL_TOKEN=[ \t]*(?=\r?$)', lambda _: 'AI_INTERNAL_TOKEN=' + secrets.token_urlsafe(48), text); p.write_text(text, encoding='utf-8')"
```

O comando preenche a variável vazia copiada do `.env.example`, sem exibir o token, e preserva um token já configurado. Mantenha o valor apenas no `.env` local; não o compartilhe na conversa nem o inclua em commits. O Compose disponibiliza esse mesmo valor para os dois serviços.

Valide a configuração sem exibir credenciais:

```bash
docker compose config --quiet
```

Se o comando terminar sem erros, prossiga com os certificados e `make build`. A mensagem `required variable AI_INTERNAL_TOKEN is missing a value` indica que a variável está ausente ou vazia no `.env`; confira se a linha `AI_INTERNAL_TOKEN=` existe e execute o comando de geração acima.

Para iniciar sem chamadas a provedores, mantenha `AI_MODE=mock`; nesse modo, `OPENAI_API_KEY` e `GEMINI_API_KEY` podem ficar vazias.

---

### 2️⃣ Gerar Certificados SSL Locais (HTTPS)

Como os arquivos de certificado (`local.crt` e `local.key`) contêm chaves de criptografia e estão ignorados no `.gitignore`, **cada desenvolvedor deve gerar seus próprios certificados locais** antes de subir a aplicação pela primeira vez.

#### Opção A: Usando o Makefile (Recomendado)

```bash
make certs

```

#### Se estiver usando Linux/Codespace

```bash
make certs-linux
```

#### Opção B: Manualmente via Terminal

**Linux / macOS / Git Bash:**

```bash
mkdir -p traefik/certs
mkcert -install
mkcert -cert-file traefik/certs/local.crt -key-file traefik/certs/local.key "localhost" "127.0.0.1"

```

**Windows (PowerShell):**

```powershell
New-Item -ItemType Directory -Force -Path traefik/certs
mkcert -install
mkcert -cert-file traefik/certs/local.crt -key-file traefik/certs/local.key "localhost" "127.0.0.1"

```

---

### 3️⃣ Subindo os Containers

Para construir as imagens e iniciar todos os serviços em primeiro plano:

```bash
# Com Makefile
make build

# Ou com Docker Compose
docker compose up --build

```

Para parar a aplicação (mantendo os dados do banco e uploads):

```bash
# Com Makefile
make down

# Ou com Docker Compose
docker compose down

# Para rodar novamente utilize
make up

# Ou

docker compose up

```

Para resetar o ambiente completo (deleta banco de dados, dados do Redis e arquivos do MinIO):

```bash
# Com Makefile
make down-v

# Ou com Docker Compose
docker compose down -v

```

---

### 4️⃣ Primeira Execução: Migrações e Superusuário

Ao subir a aplicação pela primeira vez ou após alterações de banco de dados, execute as migrações no serviço do Django e crie seu usuário de administração:

```bash
# Com Makefile
make migrate
make superuser

# Ou diretamente via Docker
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py createsuperuser

```

---

## 🛠️ Atalhos do Makefile

Disponibilizamos um `Makefile` na raiz do repositório para facilitar o dia a dia do desenvolvimento:

| Comando | Descrição |
| --- | --- |
| `make certs e certs-linux` | Instala a CA e gera os certificados SSL dentro de `traefik/certs/` |
| `make up` | Sobe todos os containers da aplicação em primeiro plano |
| `make build` | Reconstrói e sobe os containers com a flag `--build` |
| `make down` | Para e remove os containers sem deletar dados persistentes |
| `make down-v` | Para os containers e deleta todos os volumes (reseta o banco local) |
| `make logs` | Exibe os logs unificados de todos os containers em tempo real |
| `make migrate` | Executa as migrações do PostgreSQL no backend (Django) |
| `make superuser` | Abre a CLI para criação de um usuário administrador |
| `make test-backend` | Executa a suíte de testes unitários do Django |
| `make test-ia` | Executa a suíte de testes unitários do FastAPI (`pytest`) |

---



## 📦 Acessando o MinIO (Storage Local)

O MinIO é o nosso serviço de armazenamento de arquivos compatível com o Amazon S3.

### 1. Painel Web (Console de Gerenciamento)

Para visualizar os buckets, criar diretórios ou inspecionar arquivos manualmente:

* **URL:** [http://localhost:9001](http://localhost:9001)
* **Usuário Padrão:** `minioadmin`
* **Senha Padrão:** `minioadmin`

---

### 2. Como Abrir URLs de Arquivos Geradas pelo Backend

Quando o Django salva um arquivo, ele gera uma URL temporária apontando para a rede interna (`http://minio:9000/...`). Para conseguir abrir o link no seu navegador, escolha uma das alternativas abaixo:

> [!TIP]
> **⚡ Alternativa Rápida (Sem alterar configurações do sistema):**
> Substitua a palavra `minio` por `localhost` na URL do navegador:
> * ❌ **Link gerado:** `http://minio:9000/vitaly-docs/exemplo.pdf`
> * ✅ **Link para abrir:** `http://localhost:9000/vitaly-docs/exemplo.pdf`
> 
> 

> [!IMPORTANT]
> **🛠️ Configuração Definitiva: DNS Local (Recomendado)**
> Se preferir que todos os links abram automaticamente sem precisar alterar a URL manualmente toda vez, adicione a entrada local no arquivo `hosts` do seu sistema operacional:
> **No Windows:**
> 1. Abra o Bloco de Notas como **Administrador**.
> 2. Abra o arquivo em: `C:\Windows\System32\drivers\etc\hosts`
> 3. Adicione a linha no final: `127.0.0.1 minio`
> 
> 
> **No Linux / macOS:**
> 1. Abra o terminal e rode: `sudo nano /etc/hosts`
> 2. Adicione a linha no final: `127.0.0.1 minio`

## Solução de problemas no Codespaces: timeout entre containers

Se o `minio-init` falhar com `dial tcp ...:9000: i/o timeout`, mesmo com o MinIO saudável, verifique a comunicação interna. No terminal do Codespace, na raiz do projeto, execute:

```bash
docker compose exec backend python -c '
import socket
for host, port in [("db", 5432), ("redis", 6379), ("minio", 9000)]:
    try:
        with socket.create_connection((host, port), timeout=3):
            print(host, "OK")
    except OSError as error:
        print(host, error)
'
sudo iptables-legacy -S FORWARD
sudo iptables-legacy -S DOCKER-USER
```

Se os três serviços apresentarem timeout, uma possível causa é a coexistência de regras atuais do Docker com regras antigas de `iptables-legacy`. No caso encontrado neste projeto, a política antiga era `FORWARD DROP` e não havia uma regra permitindo o tráfego da rede do Compose.

Após confirmar esse cenário, descubra a interface da rede atual e libere **somente o tráfego entre containers dessa mesma rede**. O bloco abaixo usa Bash e evita duplicar a regra:

```bash
(
     -eu
    vitaly_network_id=$(docker network inspect vitaly-backend_default --format '{{.Id}}')
    vitaly_bridge="br-${vitaly_network_id:0:12}"
    ip link show "$vitaly_bridge"

    if ! sudseto iptables-legacy -C DOCKER-USER \
        -i "$vitaly_bridge" -o "$vitaly_bridge" -j ACCEPT; then
        sudo iptables-legacy -I DOCKER-USER 1 \
            -i "$vitaly_bridge" -o "$vitaly_bridge" -j ACCEPT
    fi
)
```

O nome `vitaly-backend_default` corresponde à rede padrão deste projeto. Se você usou outro nome de projeto no Compose, encontre a rede correspondente com `docker network ls` e ajuste o comando. Não reutilize um nome fixo de interface como `br-b0999e04de2e`: ele pode mudar quando a rede for recriada.

Repita o teste de conexão e, quando os serviços responderem `OK`, execute novamente o inicializador:

```bash
docker compose up -d minio-init
docker compose logs --since=2m minio-init
docker compose ps -a minio-init
```

Os logs devem confirmar a configuração do alias, a criação (ou existência) do bucket `vitaly-docs` e a permissão `private`. O estado esperado do `minio-init` ao terminar é `Exited (0)`: ele é um inicializador, não um serviço que fica rodando.

Essa regra é uma correção no firewall do Codespace e não é persistente. Se o ambiente reiniciar ou a rede Docker for recriada e o bloqueio voltar, refaça o diagnóstico e aplique a regra à interface atual. Não é necessário apagar volumes ou dados.

## 🧪 Rodando os Testes

A aplicação conta com suítes de testes automatizados para garantir a estabilidade e qualidade tanto do **Backend (Django)** quanto do **Serviço de IA (FastAPI)**.

---

### 1️⃣ Executando Todos os Testes

Para rodar a suíte completa de testes de ambos os microsserviços de uma só vez:

```bash
# Com Makefile
make test

# Ou manualmente via Docker Compose
docker compose exec backend python manage.py test && docker compose exec ia pytest
```

---

### 2️⃣ Testes do Backend (Django)

Você pode rodar toda a suíte do Django ou filtrar a execução por **app**, **arquivo**, **classe** ou **método específico** para agilizar o fluxo de desenvolvimento.

#### Rodar todos os testes do Backend:
```bash
# Com Makefile
make test-backend

# Ou diretamente via Docker Compose
docker compose exec backend python manage.py test
```

#### Execução Granular (Filtros):
```bash
# Testar um app específico
docker compose exec backend python manage.py test apps.users

# Testar um arquivo específico
docker compose exec backend python manage.py test apps.users.tests.views.test_auth_views

# Testar uma classe específica
docker compose exec backend python manage.py test apps.users.tests.views.test_auth_views.AuthFlowTest

# Testar um método específico
docker compose exec backend python manage.py test apps.users.tests.views.test_auth_views.AuthFlowTest.test_register_success
```

---

### 3️⃣ Testes do Serviço de IA (FastAPI)

Para rodar a suíte de testes unitários da IA utilizando o `pytest`:

```bash
# Com Makefile
make test-ia

# Ou diretamente via Docker Compose
docker compose exec ia pytest
```

> [!TIP]
> **⚡ Dica de Produtividade:** Durante a criação de novas rotas ou regras de negócio no Django, execute apenas o teste da **classe** ou **método** em que está trabalhando para obter *feedback* imediato sem precisar aguardar a execução de toda a suíte.
