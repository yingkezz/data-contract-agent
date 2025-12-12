# Data Contract Agent Makefile

.PHONY: help install dev db-up db-down agent agent-auto web test clean

help:
	@echo "Data Contract Agent Commands:"
	@echo ""
	@echo "  make install    - Install dependencies"
	@echo "  make db-up      - Start PostgreSQL database"
	@echo "  make db-down    - Stop PostgreSQL database"
	@echo "  make db-reset   - Reset database (destroy and recreate)"
	@echo "  make agent      - Run agent (manual approval mode)"
	@echo "  make agent-auto - Run agent (auto-apply mode)"
	@echo "  make web        - Start web dashboard"
	@echo "  make demo       - Run demo script"
	@echo "  make test       - Run tests"
	@echo "  make clean      - Clean cache files"

install:
	pip install -r requirements.txt

db-up:
	docker-compose up -d
	@echo "Waiting for database to be ready..."
	@sleep 3
	@echo "Database is ready!"

db-down:
	docker-compose down

db-reset:
	docker-compose down -v
	docker-compose up -d
	@sleep 3
	@echo "Database reset complete!"

agent:
	python run_agent.py

agent-auto:
	python run_agent.py --auto

web:
	python run_agent.py --web

demo:
	python scripts/demo_break_schema.py

test:
	pytest tests/ -v

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true

