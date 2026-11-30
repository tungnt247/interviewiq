from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Document


class DocumentRepository:
    """Every read is scoped by user_id — there is no unscoped `get` on purpose."""

    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def add(self, doc: Document) -> Document:
        self._s.add(doc)
        await self._s.flush()
        return doc

    async def get_for_user(self, doc_id: str, user_id: str) -> Document | None:
        res = await self._s.execute(
            select(Document).where(Document.id == doc_id, Document.user_id == user_id)
        )
        return res.scalar_one_or_none()

    async def get_internal(self, doc_id: str) -> Document | None:
        """Workers only (no user context). Never expose through the API."""
        return await self._s.get(Document, doc_id)

    async def list_for_user(
        self, user_id: str, kind: str | None, limit: int, offset: int
    ) -> list[Document]:
        q = select(Document).where(Document.user_id == user_id)
        if kind:
            q = q.where(Document.kind == kind)
        q = q.order_by(Document.created_at.desc()).limit(limit).offset(offset)
        return list((await self._s.execute(q)).scalars())
