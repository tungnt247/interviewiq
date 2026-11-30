import json
import os

os.environ.setdefault("ENV", "test")
os.environ.setdefault("LLM_PROVIDER", "fake")
os.environ.setdefault("QUEUE_BACKEND", "inline")
os.environ.setdefault("STATE_BACKEND", "memory")

import httpx  # noqa: E402
import pytest  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db import base as db  # noqa: E402
from app.infra.state_store import get_state_store  # noqa: E402
from app.main import create_app  # noqa: E402
from app.modules.learning.seed import seed_resources  # noqa: E402

CV_TEXT = """Nguyen Van A — Backend Developer
4 years experience with Java, Spring Boot, PostgreSQL, Docker and REST APIs.
Built a payment microservices platform. Some Vue frontend work.
"""
JD_TEXT = """Senior Backend Engineer
Required: Java, Spring Boot, Kafka, Kubernetes, PostgreSQL, Redis. 5 years.
Design and operate high-traffic microservices.
"""
COMTOR_JD = """IT Communicator (Comtor) tiếng Nhật
Yêu cầu JLPT N2, phiên dịch họp với khách hàng Nhật, 2 năm kinh nghiệm.
"""


@pytest.fixture
async def client(tmp_path):
    get_settings.cache_clear()
    settings = get_settings()
    settings.storage_local_dir = str(tmp_path / "blobs")
    from app.infra.storage import get_blob_store

    get_blob_store.cache_clear()
    get_state_store.cache_clear()
    db.configure_engine(f"sqlite+aiosqlite:///{tmp_path / 'test.db'}")
    await db.create_schema()
    async with db.SessionLocal() as s:
        await seed_resources(s)
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    await db.engine.dispose()


async def auth(client: httpx.AsyncClient, user_id: str) -> dict:
    r = await client.post("/auth/dev-token", json={"user_id": user_id})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def sse_events(body: str) -> list[tuple[str, dict]]:
    out = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines() if ": " in line)
        out.append((lines["event"], json.loads(lines["data"])))
    return out


async def upload(client, headers, kind: str, text: str) -> dict:
    r = await client.post(
        "/documents",
        headers=headers,
        data={"kind": kind},
        files={"file": (f"{kind}.txt", text.encode(), "text/plain")},
    )
    assert r.status_code == 201, r.text
    return r.json()


LONG = (
    "In my payment platform we used Spring Boot services with PostgreSQL. For example we "
    "introduced an outbox table and Kafka to publish events reliably; the trade-off was "
    "extra latency and operational cost, but we gained at-least-once delivery and could "
    "replay events. I measured p99 latency and tuned connection pools accordingly."
)


async def make_question_set(client, headers, **body) -> dict:
    cv = await upload(client, headers, "cv", CV_TEXT)
    jd = await upload(client, headers, "jd", JD_TEXT)
    payload = {
        "cv_id": cv["id"],
        "jd_id": jd["id"],
        "language": "vi",
        "question_count": 3,
        "style": "standard",
        **body,
    }
    r = await client.post("/question-sets", headers=headers, json=payload)
    assert r.status_code == 202, r.text
    assert r.json()["status"] == "ready", r.json()
    return r.json()


async def run_interview(client, headers, qs_id: str, answer=lambda i: LONG, **create) -> dict:
    """Create → start → answer until done (text mode). Returns the interview detail."""
    iv = (
        await client.post(
            "/interviews",
            headers=headers,
            json={"question_set_id": qs_id, "mode": "text", **create},
        )
    ).json()
    await client.post(f"/interviews/{iv['id']}/start", headers=headers)
    for i in range(40):
        r = await client.post(
            f"/interviews/{iv['id']}/messages", headers=headers, json={"content": answer(i)}
        )
        if sse_events(r.text)[-1][1]["interview_done"]:
            break
    return (await client.get(f"/interviews/{iv['id']}", headers=headers)).json()
