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

```bash
docker-compose up --build
```

Outros comandos úteis:
Para parar a aplicação e desconstruir os containers, use:

```Bash
docker-compose down
```

Como Rodar Comandos Django Dentro dos Containers?

Você não precisa caçar o ID do container para entrar nele. Como estamos usando o Docker Compose, você pode acessar o terminal de qualquer serviço diretamente pelo nome dele.

Por exemplo, para acessar o container do core e criar um novo app Django dentro de /core/apps/:

Garanta que a aplicação esteja rodando (docker-compose up).

Abra uma nova aba no seu terminal e execute:

```Bash
docker-compose exec core bash
```

em seguida 

```Bash
python manage.py migrate
```

Pronto! Você estará dentro do ambiente isolado do container e poderá rodar comandos do ecossistema Django normalmente:

```Bash
python manage.py test apps.records
```