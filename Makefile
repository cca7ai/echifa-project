.PHONY: help up down build logs model-logs backend-logs test-model clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# --- Docker Commands ---
up: ## Start all services
	docker compose up -d

down: ## Stop all services
	docker compose down

build: ## Build all services
	docker compose build

rebuild: ## Force rebuild all services
	docker compose build --no-cache

logs: ## Tail logs for all services
	docker compose logs -f

# --- Service-specific ---
model-up: ## Start only the ML service + dependencies
	docker compose up -d mongo redis minio model

model-logs: ## Tail ML service logs
	docker compose logs -f model

model-shell: ## Open shell in ML container
	docker compose exec model bash

backend-logs: ## Tail backend logs
	docker compose logs -f backend

# --- Testing ---
test-model: ## Run ML service tests
	docker compose exec model pytest tests/ -v

test-backend: ## Run backend tests
	docker compose exec backend ./mvnw test

# --- Database ---
mongo-shell: ## Open MongoDB shell
	docker compose exec mongo mongosh echifa

# --- Cleanup ---
clean: ## Remove all containers, volumes, and images
	docker compose down -v --rmi local
	docker system prune -f
