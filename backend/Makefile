.PHONY: install dev worker agent test lint fmt migrate revision

install:
	pip install -e ".[dev]"

dev:            ## API with in-process queue/state + fake LLM (no infra needed)
	uvicorn app.main:app --reload --port 8000

worker:         ## needs QUEUE_BACKEND=arq + Redis
	arq app.workers.main.WorkerSettings

agent:          ## LiveKit interviewer agent (needs .[realtime] + LiveKit server)
	python -m app.modules.interviews.realtime.agent dev

test:
	pytest -q

lint:
	ruff check . && ruff format --check .

fmt:
	ruff check --fix . && ruff format .

migrate:
	alembic upgrade head

revision:       ## make revision m="add column x"
	alembic revision --autogenerate -m "$(m)"
