PORT ?= 8400
MSG ?=
.PHONY: dev check plan grafo evaluar
dev:
	uv run uvicorn app.main:app --host 0.0.0.0 --port $(PORT) --reload
check:
	uv run ruff check .
	uv run pytest
plan:
	uv run python -m app.cli "$(MSG)"
grafo:
	uv run python -c "from app.grafo.construir import mermaid; print(mermaid())"
evaluar:
	uv run python -m scripts.evaluar
