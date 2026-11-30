# One image, three roles (selected by command): api | worker | agent
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY pyproject.toml ./
COPY app ./app
RUN pip install --upgrade pip && pip install ".[redis,anthropic,s3,realtime]"

COPY alembic ./alembic
COPY alembic.ini ./

RUN useradd -m appuser
USER appuser

EXPOSE 8000
# api:    uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
# worker: arq app.workers.main.WorkerSettings
# agent:  python -m app.modules.interviews.realtime.agent start
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
