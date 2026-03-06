# SourceSage App Marketplace - Makefile
# Common development tasks for FastAPI backend and React frontend

.PHONY: help install dev test lint format type-check build clean deploy

# Default target
help:
	@echo "SourceSage App Marketplace - Available Commands:"
	@echo ""
	@echo "Setup:"
	@echo "  make install         Install all dependencies"
	@echo "  make install-backend Install backend dependencies"
	@echo "  make install-frontend Install frontend dependencies"
	@echo ""
	@echo "Development:"
	@echo "  make dev             Start both backend and frontend dev servers"
	@echo "  make dev-backend     Start backend dev server"
	@echo "  make dev-frontend    Start frontend dev server"
	@echo ""
	@echo "Testing:"
	@echo "  make test            Run all tests"
	@echo "  make test-backend    Run backend tests with coverage"
	@echo "  make test-frontend   Run frontend tests"
	@echo ""
	@echo "Code Quality:"
	@echo "  make lint            Run all linters"
	@echo "  make lint-backend    Run backend linters (ruff)"
	@echo "  make lint-frontend   Run frontend linters (eslint)"
	@echo "  make format          Format all code"
	@echo "  make format-backend  Format backend code (black)"
	@echo "  make format-frontend Format frontend code (prettier)"
	@echo "  make type-check      Run type checking"
	@echo ""
	@echo "Build:"
	@echo "  make build           Build production frontend"
	@echo "  make clean           Clean build artifacts"
	@echo ""
	@echo "Docker:"
	@echo "  make docker-up       Start Docker services"
	@echo "  make docker-down     Stop Docker services"
	@echo "  make docker-build    Build Docker images"
	@echo ""

# Installation
install: install-backend install-frontend

install-backend:
	cd backend && pip install -e ".[dev]"

install-frontend:
	cd frontend && npm install

# Development
dev:
	@echo "Starting development servers..."
	@echo "Backend: http://localhost:8000"
	@echo "Frontend: http://localhost:5173"
	@make dev-backend &
	@make dev-frontend

dev-backend:
	cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend:
	cd frontend && npm run dev

# Testing
test: test-backend test-frontend

test-backend:
	cd backend && python -m pytest -v --cov=app --cov-report=term-missing

test-frontend:
	cd frontend && npm test

# Code Quality
lint: lint-backend lint-frontend

lint-backend:
	cd backend && ruff check app tests
	cd backend && mypy app --ignore-missing-imports

lint-frontend:
	cd frontend && npm run lint

format: format-backend format-frontend

format-backend:
	cd backend && black app tests
	cd backend && ruff check --fix app tests

format-frontend:
	cd frontend && npx prettier --write "src/**/*.{ts,tsx}"

type-check:
	cd backend && mypy app --ignore-missing-imports
	cd frontend && npm run type-check

# Build
build:
	cd frontend && npm run build

clean:
	cd frontend && rm -rf dist node_modules
	cd backend && rm -rf __pycache__ .pytest_cache .mypy_cache *.egg-info
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete

# Docker
docker-up:
	docker-compose up -d

docker-down:
	docker-compose down

docker-build:
	docker-compose build

# Database
db-migrate:
	cd backend && alembic upgrade head

db-rollback:
	cd backend && alembic downgrade -1

db-seed:
	@echo "Seeding database..."
	cd backend && python -c "from app.db.seed import seed_database; seed_database()"

# Deployment
deploy-vercel:
	vercel --prod

# CI - Run all checks
ci: lint type-check test build
	@echo "All CI checks passed!"
