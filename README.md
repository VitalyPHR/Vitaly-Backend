# Vitaly

Repositório Oficial do Backend do Projeto Vitaly

## COMO RODAR NA SUA MÁQUINA (ATENÇÃO)

*REQUISITOS: DOCKER INSTALADO NA SUA MÁQUINA*

> **Passo 1:** Faça uma cópia do arquivo `.env.example` e mude o nome da cópia para `.env`. 
> *(Mantenha o `.env.example` intacto para que outros desenvolvedores tenham o modelo).*

>[!WARNING]
> O arquivo `.env` original jamais deve ir para um commit! Nosso arquivo `.gitignore` já está configurado para protegê-lo, mas fique atento para não forçar o envio de credenciais.

---

### Como Construir e Subir os Containers?

Certifique-se de estar na pasta raiz do projeto (`./vitaly-backend`) e execute o comando abaixo no terminal:

--build recria as imagens

```bash
docker-compose up --build
```

sem --build ele utiliza as imagens salvas no computador

```bash
docker-compose up
```

Outros comandos úteis:
Para parar a aplicação e desconstruir os containers, use:

```Bash
docker-compose down
```

para parar a aplicação, desconstruir os containers e remover os volumes (dados armazenados no backend)

```Bash
docker-compose down -v
```

Como Rodar Comandos Django Dentro dos Containers?

Você não precisa caçar o ID do container para entrar nele. Como estamos usando o Docker Compose, você pode acessar o terminal de qualquer serviço diretamente pelo nome dele.

Por exemplo, para acessar o container do backend e criar um novo app Django dentro de /backend/apps/:

Garanta que a aplicação esteja rodando (docker-compose up).

Abra uma nova aba no seu terminal e execute:

```Bash
docker-compose exec backend bash
```

em seguida 

```Bash
python manage.py migrate
```

Pronto! Você estará dentro do ambiente isolado do container e poderá rodar comandos do ecossistema Django normalmente:

```Bash
python manage.py test apps.records
```

---


## 📦 ACESSANDO O MINIO (STORAGE LOCAL)

O MinIO é o nosso serviço de armazenamento de arquivos compatível com o Amazon S3. 

### 1. Painel Web (Console de Gerenciamento)
Para visualizar os buckets, criar diretórios ou inspecionar arquivos manualmente:
* **URL:** [http://localhost:9001](http://localhost:9001)
* **Usuário Padrão:** `minioadmin`
* **Senha Padrão:** `minioadmin`

---

### 2. Como Abrir URLs de Arquivos Geradas pelo Backend
Quando o Django salva um arquivo, ele gera uma URL temporária apontando para a rede interna (`http://minio:9000/...`). Para conseguir abrir o link no seu navegador, escolha uma das alternativas abaixo:

>[!TIP]
> **⚡ ALTERNATIVA RÁPIDA (Sem alterar configurações do sistema):**
> Você pode apenas **alterar a palavra `minio` para `localhost`** na URL do navegador:
> 
> * ❌ **Link gerado:** `http://minio:9000/vitaly-docs/exemplo.pdf`
> * ✅ **Link para abrir:** `http://localhost:9000/vitaly-docs/exemplo.pdf`

---

>[!IMPORTANT]
> **🛠️ CONFIGURAÇÃO DEFINITIVA: DNS Local (Recomendado)**
> Se preferir que todos os links abram automaticamente sem precisar alterar a URL manualmente toda vez:
>
> **No Windows:**
> 1. Abra o Bloco de Notas como **Administrador**.
> 2. Abra o arquivo em: `C:\Windows\System32\drivers\etc\hosts`
> 3. Adicione a linha no final: `127.0.0.1 minio`
>
> **No Linux / macOS:**
> 1. Abra o terminal e rode: `sudo nano /etc/hosts`
> 2. Adicione a linha no final: `127.0.0.1 minio`