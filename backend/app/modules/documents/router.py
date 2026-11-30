from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.infra.queue import get_queue
from app.infra.storage import get_blob_store
from app.llm.factory import get_llm
from app.modules.documents.schemas import DocumentOut
from app.modules.documents.service import DocumentService

router = APIRouter(prefix="/documents", tags=["documents"])


def _svc(db: AsyncSession = Depends(get_db)) -> DocumentService:
    return DocumentService(db, get_blob_store(), get_queue(), get_llm())


@router.post("", response_model=DocumentOut, status_code=201)
async def upload_document(
    kind: Literal["cv", "jd"] = Form(...),
    file: UploadFile = File(...),
    user: CurrentUser = Depends(current_user),
    svc: DocumentService = Depends(_svc),
):
    """Upload a CV or JD. Parsing is async: poll GET /documents/{id} until `parsed`."""
    data = await file.read()
    return await svc.upload(
        user_id=user.id,
        kind=kind,
        filename=file.filename or "upload",
        content_type=file.content_type or "",
        data=data,
    )


@router.get("", response_model=list[DocumentOut])
async def list_documents(
    kind: Literal["cv", "jd"] | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(current_user),
    svc: DocumentService = Depends(_svc),
):
    return await svc.list_for_user(user.id, kind, limit, offset)


@router.get("/{doc_id}", response_model=DocumentOut)
async def get_document(
    doc_id: str, user: CurrentUser = Depends(current_user), svc: DocumentService = Depends(_svc)
):
    return await svc.get(doc_id, user.id)
