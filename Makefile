.PHONY: installer types api web demo verifier lint tests-api tests-web contrat build

installer: ## Dépendances des deux moitiés
	cd backend && uv sync
	cd frontend && npm ci

types: ## Types TypeScript, après toute modification de api/openapi.yaml
	cd frontend && npm run api:types

demo: ## Base locale avec un hôtel de démonstration
	mkdir -p backend/data
	cd backend && uv run alembic upgrade head && uv run python -m ma_gouvernante demo

api: ## Serveur de développement, port 8000
	cd backend && uv run uvicorn --factory ma_gouvernante.main:creer_app --reload --port 8000 --timeout-graceful-shutdown 1

web: ## Interface de développement, port 5173
	cd frontend && npm run dev

verifier: lint tests-api tests-web contrat build ## Tout vérifier : make -j verifier

lint:
	cd backend && uv run ruff check . && uv run ruff format --check .
tests-api:
	cd backend && uv run pytest -q
tests-web:
	cd frontend && npm test
contrat:
	cd frontend && npm run api:verifier
build:
	cd frontend && npm run build
