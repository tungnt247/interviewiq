from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import text

from app.appearance.defaults import persona_default
from app.appearance.router import router as appearance_router
from app.core.config import get_settings
from app.core.errors import Unprocessable, install_error_handlers
from app.core.logging import setup_logging
from app.core.security import issue_token
from app.db import base as db
from app.domains.registry import all_domains
from app.i18n.languages import LANGUAGES
from app.interviewers.personas import personas_for
from app.interviewers.styles import STYLES
from app.modules import results_router
from app.modules.coding.router import router as coding_router
from app.modules.cvdoctor.router import router as cvdoctor_router
from app.modules.delivery.router import router as delivery_router
from app.modules.documents.router import router as documents_router
from app.modules.interpretation.router import router as interpretation_router
from app.modules.interviews.router import router as interviews_router
from app.modules.learning.seed import seed_resources
from app.modules.onsite.router import router as onsite_router
from app.modules.orgs.router import router as orgs_router
from app.modules.practice.router import router as practice_router
from app.modules.question_bank.router import router as question_sets_router
from app.modules.sdlc.router import router as sdlc_router
from app.modules.selfintro.router import router as selfintro_router
from app.modules.stories.router import router as stories_router
from app.modules.tutor.router import router as tutor_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    s = get_settings()
    if s.env != "test":
        setup_logging()
    if s.auto_create_schema:
        await db.create_schema()
        async with db.SessionLocal() as session:
            await seed_resources(session)
    yield
    await db.engine.dispose()


# ------------------------------------------------------------------ small routers
meta = APIRouter(tags=["meta"])


@meta.get("/healthz")
async def healthz() -> dict:
    return {"ok": True}


@meta.get("/readyz")
async def readyz() -> dict:
    async with db.SessionLocal() as session:
        await session.execute(text("SELECT 1"))
    return {"ok": True}


@meta.get("/meta/languages")
async def languages() -> list[dict]:
    return [
        {"code": lang.code, "name": lang.name, "native_name": lang.native_name}
        for lang in LANGUAGES.values()
    ]


@meta.get("/meta/domains")
async def domains() -> list[dict]:
    return [
        {
            "key": p.key,
            "name": p.name,
            "levels": list(p.levels),
            "requires_secondary_language": p.requires_secondary_language,
            "competencies": [{"key": c.key, "name": c.name} for c in p.competencies],
        }
        for p in all_domains()
    ]


@meta.get("/meta/interviewers")
async def interviewers(domain: str = "it", language: str | None = None) -> list[dict]:
    """Interviewer experts for the picker. `title` is localized when `language` is given."""
    return [
        {
            "key": p.key,
            "name": p.display_name,
            "title": p.title(language or "en"),
            "titles": p.titles,
            "expertise": p.expertise,
            "personality": p.personality,
            "company_context": p.company_context,
            "focus_competencies": list(p.focus_competencies),
            "languages": list(p.languages) if p.languages else list(LANGUAGES),
            "recommended_levels": list(p.recommended_levels),
            "default_style": p.default_style,
            "voice": p.voice,
            # Default look (rendered client-side by the avatar renderer) for picker cards.
            "appearance": persona_default(p.key, p.default_style).model_dump(),
        }
        for p in personas_for(domain, language)
    ]


@meta.get("/meta/styles")
async def styles() -> list[dict]:
    return [
        {
            "key": s.key,
            "name": s.name,
            "description": s.description,
            "follow_ups": {"min": s.min_follow_ups, "max": s.max_follow_ups},
            "hints": s.allow_hints,
            "difficulty_shift": s.difficulty_shift,
            "question_count_multiplier": s.count_multiplier,
            "expected_answer": s.expected_answer,
            "tags": list(s.tags),
        }
        for s in STYLES.values()
    ]


class DevTokenRequest(BaseModel):
    user_id: str
    email: str | None = None


dev_auth = APIRouter(prefix="/auth", tags=["auth (dev only)"])


@dev_auth.post("/dev-token")
async def dev_token(body: DevTokenRequest) -> dict:
    """Dev/test convenience. In prod, tokens come from the IdP and this route is absent."""
    if get_settings().env not in ("dev", "test"):
        raise Unprocessable("Disabled outside dev")
    return {"access_token": issue_token(body.user_id, body.email), "token_type": "bearer"}


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title=f"{s.app_name} API", version="0.7.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    install_error_handlers(app)
    app.include_router(meta)
    if s.env in ("dev", "test"):
        app.include_router(dev_auth)
    app.include_router(documents_router)
    app.include_router(question_sets_router)
    app.include_router(interviews_router)
    app.include_router(results_router.router)
    app.include_router(appearance_router)
    for r in (
        practice_router,
        tutor_router,
        stories_router,
        onsite_router,
        coding_router,
        delivery_router,
        interpretation_router,
        cvdoctor_router,
        selfintro_router,
        orgs_router,
        sdlc_router,
    ):
        app.include_router(r)
    return app


app = create_app()
