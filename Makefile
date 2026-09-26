.PHONY: help up down restart logs build migrate certs test-backend test-ia

help: ## Exibe este menu de ajuda
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-15s\033[0m %s\n", $$1, $$2}'

certs: ## Gera os certificados SSL locais via mkcert (Windows Compatible)
	@if not exist "traefik\certs" mkdir "traefik\certs"
	@mkcert -install
	@mkcert -cert-file traefik/certs/local.crt -key-file traefik/certs/local.key "localhost" "127.0.0.1"
	@echo Certificados SSL locais gerados com sucesso!

certs-linux: ## Gera os certificados SSL locais via mkcert (Linux/Codespaces Compatible)
	@mkdir -p traefik/certs
	@mkcert -install
	@mkcert -cert-file traefik/certs/local.crt -key-file traefik/certs/local.key "localhost" "127.0.0.1"
	@echo "Certificados SSL locais gerados com sucesso!"

up: ## Sobe todos os containers da aplicação 
	docker compose up

up-d: ## Sobe todos os containers da aplicação em segundo plano
	docker compose up -d

build: ## Constrói e sobe as imagens Docker
	docker compose up --build

down: ## Para e remove todos os containers
	docker compose down

down-v: ## Para os containers e limpa os volumes (Warning: apaga o banco local)
	docker compose down -v

logs: ## Exibe os logs de todos os containers em tempo real
	docker compose logs -f

migrate: ## Executa as migrações no Django
	docker compose exec backend python manage.py migrate

superuser: ## Cria um superusuário no Django
	docker compose exec backend python manage.py createsuperuser

backend-bash:
	docker compose exec backend bash


check_medications_translation: ## Verifica se o arquivo ddi_to_pt.json está ordenado alfabeticamente>
	docker compose exec backend python manage.py check_sorted_medications_translation


import_anvisa_catalog: ## Importa o catálogo da Anvisa para o banco de dados
	docker compose exec backend python manage.py import_anvisa_catalog --file=data/raw/anvisa/ANVISA_PMC_2026_09.xlsx


import_ddinter_interactions: ## Importa as interações do DDI para o banco de dados
	docker compose exec backend python manage.py import_ddinter_interactions

test-backend: ## Executa os testes automatizados do Django
	docker compose exec backend python manage.py test

test-ia: ## Executa os testes automatizados do FastAPI
	docker compose exec ia pytest