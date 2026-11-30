import asyncio
import hashlib
import hmac
import io
import time

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.appearance.defaults import persona_default
from app.appearance.schemas import (
    BackgroundImageOut,
    CandidateAppearance,
    InterviewerAppearance,
    PresetIn,
    PresetPatch,
    ResolvedAppearance,
)
from app.core.config import Settings, get_settings
from app.core.errors import Conflict, NotFound, Unprocessable
from app.db.base import new_id
from app.db.models import AppearancePreset, BackgroundImage, Interview
from app.infra.storage import BlobStore
from app.interviewers.personas import PERSONAS

MAX_PRESETS_PER_TARGET = 20
MAX_BACKGROUNDS = 20
MAX_BG_BYTES = 5 * 1024 * 1024
MAX_BG_SIDE = 1920
MAX_INPUT_PIXELS = 40_000_000  # refuse decompression bombs before decoding
URL_TTL_S = 3600


def _sign(secret: str, image_id: str, exp: int) -> str:
    return hmac.new(secret.encode(), f"bg:{image_id}:{exp}".encode(), hashlib.sha256).hexdigest()


def _reencode(data: bytes) -> tuple[bytes, int, int]:
    """Decode → strip metadata (EXIF/GPS) → downscale → JPEG. Runs off the event loop."""
    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(io.BytesIO(data)) as probe:
            if probe.format not in ("PNG", "JPEG", "WEBP"):
                raise Unprocessable("Background must be a PNG, JPEG or WebP image")
            if probe.width * probe.height > MAX_INPUT_PIXELS:
                raise Unprocessable("Image dimensions are too large")
            img = probe.convert("RGB")  # drops alpha + all metadata
    except UnidentifiedImageError as exc:
        raise Unprocessable("File is not a valid image") from exc
    img.thumbnail((MAX_BG_SIDE, MAX_BG_SIDE))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=85, optimize=True)
    return out.getvalue(), img.width, img.height


class AppearanceService:
    def __init__(
        self, session: AsyncSession, blobs: BlobStore, settings: Settings | None = None
    ) -> None:
        self._s = session
        self._blobs = blobs
        self._settings = settings or get_settings()

    # ------------------------------------------------------------------ presets
    async def list_presets(self, user_id: str, target: str | None) -> list[AppearancePreset]:
        q = select(AppearancePreset).where(AppearancePreset.user_id == user_id)
        if target:
            q = q.where(AppearancePreset.target == target)
        return list((await self._s.execute(q.order_by(AppearancePreset.created_at))).scalars())

    async def _preset(self, preset_id: str, user_id: str) -> AppearancePreset:
        p = (
            await self._s.execute(
                select(AppearancePreset).where(
                    AppearancePreset.id == preset_id, AppearancePreset.user_id == user_id
                )
            )
        ).scalar_one_or_none()
        if p is None:
            raise NotFound("Preset not found")
        return p

    async def create_preset(self, user_id: str, body: PresetIn) -> AppearancePreset:
        config = body.parsed()
        if body.persona is not None:
            if body.target != "interviewer":
                raise Unprocessable("Only interviewer presets can be tied to an expert")
            if body.persona not in PERSONAS:
                raise Unprocessable(f"Unknown interviewer '{body.persona}'")
        if isinstance(config, CandidateAppearance):
            await self.check_candidate_refs(user_id, config)
        count = await self._s.scalar(
            select(func.count())
            .select_from(AppearancePreset)
            .where(AppearancePreset.user_id == user_id, AppearancePreset.target == body.target)
        )
        if count >= MAX_PRESETS_PER_TARGET:
            raise Conflict(f"At most {MAX_PRESETS_PER_TARGET} {body.target} presets")
        preset = AppearancePreset(
            user_id=user_id,
            target=body.target,
            name=body.name,
            persona=body.persona,
            is_default=False,
            config=config.model_dump(),
        )
        self._s.add(preset)
        await self._s.flush()
        if body.is_default:
            await self._make_default(preset)
        await self._s.commit()
        return preset

    async def update_preset(
        self, preset_id: str, user_id: str, body: PresetPatch
    ) -> AppearancePreset:
        p = await self._preset(preset_id, user_id)
        if body.name is not None:
            p.name = body.name
        if body.config is not None:
            config = PresetIn(target=p.target, name=p.name, config=body.config).parsed()
            if isinstance(config, CandidateAppearance):
                await self.check_candidate_refs(user_id, config)
            p.config = config.model_dump()
        if body.is_default is True:
            await self._make_default(p)
        elif body.is_default is False:
            p.is_default = False
        await self._s.commit()
        return p

    async def delete_preset(self, preset_id: str, user_id: str) -> None:
        await self._s.delete(await self._preset(preset_id, user_id))
        await self._s.commit()

    async def _make_default(self, p: AppearancePreset) -> None:
        """One default per (user, target, persona scope)."""
        scope = (
            AppearancePreset.persona.is_(None)
            if p.persona is None
            else AppearancePreset.persona == p.persona
        )
        await self._s.execute(
            update(AppearancePreset)
            .where(
                AppearancePreset.user_id == p.user_id,
                AppearancePreset.target == p.target,
                scope,
                AppearancePreset.id != p.id,
            )
            .values(is_default=False)
        )
        p.is_default = True

    # ------------------------------------------------------------------ backgrounds
    async def upload_background(self, user_id: str, data: bytes) -> BackgroundImage:
        if not data:
            raise Unprocessable("Empty file")
        if len(data) > MAX_BG_BYTES:
            raise Unprocessable("Background image exceeds 5 MB")
        count = await self._s.scalar(
            select(func.count())
            .select_from(BackgroundImage)
            .where(BackgroundImage.user_id == user_id)
        )
        if count >= MAX_BACKGROUNDS:
            raise Conflict(f"At most {MAX_BACKGROUNDS} background images; delete one first")
        jpeg, w, h = await asyncio.to_thread(_reencode, data)
        img_id = new_id()
        key = f"users/{user_id}/backgrounds/{img_id}.jpg"
        await self._blobs.put(key, jpeg, "image/jpeg")
        img = BackgroundImage(
            id=img_id,
            user_id=user_id,
            storage_key=key,
            content_type="image/jpeg",
            size_bytes=len(jpeg),
            width=w,
            height=h,
        )
        self._s.add(img)
        await self._s.commit()
        return img

    async def list_backgrounds(self, user_id: str) -> list[BackgroundImageOut]:
        rows = (
            await self._s.execute(
                select(BackgroundImage)
                .where(BackgroundImage.user_id == user_id)
                .order_by(BackgroundImage.created_at)
            )
        ).scalars()
        return [self.background_out(r) for r in rows]

    async def delete_background(self, image_id: str, user_id: str) -> None:
        img = await self._background(image_id, user_id)
        await self._blobs.delete(img.storage_key)
        await self._s.delete(img)
        await self._s.commit()

    async def _background(self, image_id: str, user_id: str) -> BackgroundImage:
        img = (
            await self._s.execute(
                select(BackgroundImage).where(
                    BackgroundImage.id == image_id, BackgroundImage.user_id == user_id
                )
            )
        ).scalar_one_or_none()
        if img is None:
            raise NotFound("Background image not found")
        return img

    def signed_url(self, image_id: str, ttl_s: int = URL_TTL_S) -> str:
        """Browsers load virtual backgrounds as plain <img> URLs (no auth header), so the
        URL itself carries a short-lived HMAC. In prod with S3, swap for a presigned URL."""
        exp = int(time.time()) + ttl_s
        sig = _sign(self._settings.jwt_secret, image_id, exp)
        return (
            f"{self._settings.public_api_url}/appearance/backgrounds/{image_id}/file"
            f"?exp={exp}&sig={sig}"
        )

    def background_out(self, img: BackgroundImage) -> BackgroundImageOut:
        return BackgroundImageOut(
            id=img.id,
            width=img.width,
            height=img.height,
            size_bytes=img.size_bytes,
            url=self.signed_url(img.id),
        )

    async def read_signed(self, image_id: str, exp: int, sig: str) -> bytes:
        good = hmac.compare_digest(sig, _sign(self._settings.jwt_secret, image_id, exp))
        if not good or exp < time.time():
            raise NotFound("Link expired or invalid")  # 404: don't reveal existence
        img = await self._s.get(BackgroundImage, image_id)
        if img is None:
            raise NotFound("Link expired or invalid")
        return await self._blobs.get(img.storage_key)

    async def check_candidate_refs(self, user_id: str, cand: CandidateAppearance) -> None:
        if cand.background.mode == "image" and cand.background.image_id:
            await self._background(cand.background.image_id, user_id)  # ownership

    # ------------------------------------------------------------------ interviews
    async def resolve(
        self,
        *,
        user_id: str,
        persona: str,
        style: str,
        interviewer: InterviewerAppearance | None = None,
        interviewer_preset_id: str | None = None,
        candidate: CandidateAppearance | None = None,
        candidate_preset_id: str | None = None,
    ) -> tuple[dict, dict]:
        """Precedence: explicit config > named preset > user's default preset
        (interviewer: default for this expert, then a global one) > expert's own look."""
        if interviewer is None and interviewer_preset_id:
            p = await self._preset(interviewer_preset_id, user_id)
            if p.target != "interviewer":
                raise Unprocessable("interviewer_preset_id is not an interviewer preset")
            interviewer = InterviewerAppearance.model_validate(p.config)
        if interviewer is None:
            interviewer = await self._default_interviewer(user_id, persona)
        if interviewer is None:
            interviewer = persona_default(persona, style)

        if candidate is None and candidate_preset_id:
            p = await self._preset(candidate_preset_id, user_id)
            if p.target != "candidate":
                raise Unprocessable("candidate_preset_id is not a candidate preset")
            candidate = CandidateAppearance.model_validate(p.config)
        if candidate is None:
            p = (
                (
                    await self._s.execute(
                        select(AppearancePreset).where(
                            AppearancePreset.user_id == user_id,
                            AppearancePreset.target == "candidate",
                            AppearancePreset.is_default.is_(True),
                        )
                    )
                )
                .scalars()
                .first()
            )
            candidate = CandidateAppearance.model_validate(p.config) if p else CandidateAppearance()
        await self.check_candidate_refs(user_id, candidate)
        return interviewer.model_dump(), candidate.model_dump()

    async def _default_interviewer(
        self, user_id: str, persona: str
    ) -> InterviewerAppearance | None:
        rows = list(
            (
                await self._s.execute(
                    select(AppearancePreset).where(
                        AppearancePreset.user_id == user_id,
                        AppearancePreset.target == "interviewer",
                        AppearancePreset.is_default.is_(True),
                    )
                )
            ).scalars()
        )
        chosen = next((r for r in rows if r.persona == persona), None) or next(
            (r for r in rows if r.persona is None), None
        )
        return InterviewerAppearance.model_validate(chosen.config) if chosen else None

    def view(self, iv: Interview) -> ResolvedAppearance:
        interviewer = InterviewerAppearance.model_validate(
            iv.interviewer_appearance or persona_default(iv.persona, iv.style).model_dump()
        )
        candidate = CandidateAppearance.model_validate(iv.candidate_appearance or {})
        url = None
        if candidate.background.mode == "image" and candidate.background.image_id:
            url = self.signed_url(candidate.background.image_id)
        return ResolvedAppearance(
            interviewer=interviewer, candidate=candidate, candidate_background_url=url
        )

    async def patch_interview(
        self,
        iv: Interview,
        interviewer: InterviewerAppearance | None,
        candidate: CandidateAppearance | None,
    ) -> ResolvedAppearance:
        """Change looks before or during the call (e.g. turn on blur mid-interview)."""
        if iv.status not in ("created", "live"):
            raise Conflict(f"Interview is {iv.status}; appearance can no longer change")
        if interviewer is not None:
            iv.interviewer_appearance = interviewer.model_dump()
        if candidate is not None:
            await self.check_candidate_refs(iv.user_id, candidate)
            iv.candidate_appearance = candidate.model_dump()
        await self._s.commit()
        return self.view(iv)
