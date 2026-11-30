import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import NotFound, Unprocessable
from app.db.base import new_id
from app.db.models import Document
from app.infra.queue import TaskQueue
from app.infra.storage import BlobStore
from app.llm.base import LLMClient, untrusted
from app.modules.documents.extract import detect_format, detect_language, extract_text
from app.modules.documents.repository import DocumentRepository
from app.modules.documents.schemas import CandidateProfile, DocKind, JobProfile

log = logging.getLogger(__name__)

_SYSTEM = (
    "You are an expert technical recruiter. Extract structured, factual information from "
    "the document. Do not invent facts; leave fields empty when unknown. Normalise skill "
    "names (e.g. 'SpringBoot' → 'Spring Boot'). Keep free-text fields in English."
)


class DocumentService:
    def __init__(
        self, session: AsyncSession, blobs: BlobStore, queue: TaskQueue, llm: LLMClient
    ) -> None:
        self._s = session
        self._repo = DocumentRepository(session)
        self._blobs = blobs
        self._queue = queue
        self._llm = llm

    async def upload(
        self, *, user_id: str, kind: DocKind, filename: str, content_type: str, data: bytes
    ) -> Document:
        max_bytes = get_settings().max_upload_mb * 1024 * 1024
        if len(data) > max_bytes:
            raise Unprocessable(f"File exceeds {get_settings().max_upload_mb} MB")
        if not data:
            raise Unprocessable("Empty file")
        fmt = detect_format(filename, content_type)

        doc_id = new_id()
        key = f"users/{user_id}/documents/{doc_id}.{fmt}"
        await self._blobs.put(key, data, content_type)
        doc = await self._repo.add(
            Document(
                id=doc_id,
                user_id=user_id,
                kind=kind,
                filename=filename[:255],
                content_type=content_type,
                storage_key=key,
                size_bytes=len(data),
            )
        )
        await self._s.commit()  # make the row visible to the worker before enqueueing
        await self._queue.enqueue("parse_document", job_id=f"parse:{doc.id}", document_id=doc.id)
        await self._s.refresh(doc)
        return doc

    async def get(self, doc_id: str, user_id: str) -> Document:
        doc = await self._repo.get_for_user(doc_id, user_id)
        if doc is None:
            raise NotFound("Document not found")
        return doc

    async def list_for_user(self, user_id: str, kind: str | None, limit: int, offset: int):
        return await self._repo.list_for_user(user_id, kind, limit, offset)

    # ---------------------------------------------------------------- worker side
    async def parse(self, doc_id: str) -> None:
        doc = await self._repo.get_internal(doc_id)
        if doc is None or doc.status == "parsed":
            return  # idempotent
        doc.status = "parsing"
        await self._s.flush()
        try:
            fmt = detect_format(doc.filename, doc.content_type)
            text = await extract_text(await self._blobs.get(doc.storage_key), fmt)
            doc.text = text
            doc.detected_language = detect_language(text)
            schema = CandidateProfile if doc.kind == "cv" else JobProfile
            label = "candidate_cv" if doc.kind == "cv" else "job_description"
            result = await self._llm.complete_json(
                task=f"documents.extract_{doc.kind}",
                system=_SYSTEM,
                prompt=f"Extract a {schema.__name__}.\n\n{untrusted(label, text)}",
                schema=schema,
                tier="fast",
                context={"text": text},
            )
            doc.profile = result.data.model_dump()
            doc.status = "parsed"
            doc.error = None
        except Exception as exc:  # surfaced to the user via status/error
            log.exception("document parse failed", extra={"job": "parse_document"})
            doc.status = "failed"
            doc.error = str(exc)[:500]
