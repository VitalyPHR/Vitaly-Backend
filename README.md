# Vitaly — Monorepo Backend & IA

Repositório Oficial dos Serviços de Backend (Django) e Inteligência Artificial (FastAPI) do Projeto **Vitaly**.

---

## 🏛️ Arquitetura de Serviços & Rotas

A aplicação utiliza o **Traefik** como API Gateway e Reverse Proxy na porta **80**. Você não precisa acessar as portas internas dos microsserviços diretamente.

| Serviço | Endereço Interno | Rota Pública (Traefik Gateway) | Descrição |
| :--- | :--- | :--- | :--- |
| **API Gateway** | `traefik:80` | `http://localhost` | Ponto de entrada único da aplicação |
| **Core Service** | `backend:8000` | `http://localhost/` | API Principal em Django (Autenticação, Prontuário, Exames) |
| **AI Service** | `ia:8001` | `http://localhost/api/v1/ai/` | Microsserviço de IA em FastAPI (OCR e Chatbot) |
| **Traefik Dashboard** | `traefik:8080` | `http://localhost:8080` | Painel visual de rotas e conexões do Gateway |
| **MinIO Console** | `minio:9001` | `http://localhost:9001` | Console Web do Storage S3 local |

---

## 🚀 Como Rodar a Aplicação

### 📋 Requisitos Prévios
* **Docker** e **Docker Compose** instalados na sua máquina.

---

### 1️⃣ Configuração de Variáveis de Ambiente
Faça uma cópia do arquivo `.env.example` e renomeie para `.env`:

```bash
cp .env.example .env

```

> [!WARNING]
> O arquivo `.env` original jamais deve ir para um commit! O nosso arquivo `.gitignore` já está configurado para protegê-lo, mas fique atento para não forçar o envio de credenciais.

---

### 2️⃣ Subindo os Containers

Para construir as imagens e iniciar todos os serviços em segundo plano:

```bash
docker compose up -d --build

```

Para parar a aplicação e desconstruir os containers (mantendo os dados do banco e uploads):

```bash
docker compose down

```

Para resetar o ambiente completo (deleta banco de dados, dados do Redis e arquivos do MinIO):

```bash
docker compose down -v

```

---

### 3️⃣ Primeira Execução: Migrações e Superusuário

Ao subir a aplicação pela primeira vez ou após alterações de banco de dados, execute as migrações no serviço do Django e crie seu usuário de administração:

```bash
# Executa as migrações do banco de dados PostgreSQL
docker compose exec backend python manage.py migrate

# Cria o usuário administrador para o Django Admin
docker compose exec backend python manage.py createsuperuser

```

---

## 💻 Comandos Úteis no Desenvolvimento

Como estamos utilizando o Docker Compose, você pode rodar comandos do ecossistema Django ou FastAPI diretamente pelo terminal sem precisar entrar no container:

### 🐍 Django (Core Service)

```bash
# Rodar a suíte completa de testes automatizados
docker compose exec backend python manage.py test

# Rodar testes de um aplicativo específico (ex: apps.records)
docker compose exec backend python manage.py test apps.records

# Criar novas migrações após alterar um Model
docker compose exec backend python manage.py makemigrations

```

### ⚡ FastAPI (AI Service)

```bash
# Rodar suíte de testes do FastAPI (pytest)
docker compose exec ia pytest

```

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
> 
> 