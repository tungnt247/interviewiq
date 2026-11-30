"""Delivery analytics computed ON THE DEVICE (MediaPipe face landmarks + mic analysis).
The server only receives aggregates. We measure observable behaviour (looking at the camera,
pauses, vocal variety) — never emotions or personality, which are unreliable, biased and
increasingly restricted in hiring/education contexts."""

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflict
from app.modules.common import owned_interview


class DeliveryIn(BaseModel):
    samples: int = Field(ge=1, le=100_000, description="Analysed frames/seconds")
    speaking_time_s: float = Field(ge=0, le=6 * 3600)
    face_visible_pct: float | None = Field(None, ge=0, le=1)
    eye_contact_pct: float | None = Field(None, ge=0, le=1)
    head_movement: float | None = Field(None, ge=0, le=1, description="0 still … 1 restless")
    pause_ratio: float = Field(ge=0, le=1, description="Silence share while it's your turn")
    long_pauses: int = Field(ge=0, le=10_000, description="Pauses > 3 s mid-answer")
    pitch_variability: float | None = Field(None, ge=0, le=24, description="Semitones std")
    consent: bool = Field(description="User opted in to on-device analysis")


def tips(m: DeliveryIn) -> list[dict]:
    """Rule-based, explainable tips (codes are localised in the UI)."""
    out: list[dict] = []
    if m.face_visible_pct is not None and m.face_visible_pct < 0.8:
        out.append({"code": "face_off_frame", "level": "warn"})
    if m.eye_contact_pct is not None:
        if m.eye_contact_pct < 0.45:
            out.append({"code": "eye_contact_low", "level": "warn"})
        elif m.eye_contact_pct >= 0.7:
            out.append({"code": "eye_contact_good", "level": "good"})
    if m.head_movement is not None and m.head_movement > 0.6:
        out.append({"code": "restless", "level": "info"})
    if m.long_pauses >= 3:
        out.append({"code": "long_pauses", "level": "info", "count": m.long_pauses})
    if m.pitch_variability is not None:
        if m.pitch_variability < 1.5:
            out.append({"code": "monotone", "level": "info"})
        elif m.pitch_variability >= 3:
            out.append({"code": "lively_voice", "level": "good"})
    return out


class DeliveryService:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def record(self, user_id: str, interview_id: str, body: DeliveryIn) -> dict:
        if not body.consent:
            raise Conflict("Delivery analysis requires explicit consent")
        iv = await owned_interview(self._s, interview_id, user_id)
        if iv.status in ("created", "abandoned", "failed"):
            raise Conflict(f"Interview is {iv.status}")
        camera = (iv.candidate_appearance or {}).get("video_mode", "camera") == "camera"
        data = body.model_dump(exclude={"consent"})
        if not camera:  # no real face on video → visual metrics are meaningless
            data.update(face_visible_pct=None, eye_contact_pct=None, head_movement=None)
        metrics = {**data, "tips": tips(DeliveryIn(**data, consent=True))}
        iv.delivery_metrics = metrics
        await self._s.commit()
        return metrics
