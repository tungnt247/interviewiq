"""Appearance of the AI interviewer and of the candidate in the video call.

Keys here are the contract with the frontend renderer (frontend/packages/core/src/avatar/spec.ts);
a test keeps the two in sync. Everything is an enum on purpose: avatars are composed
from generic parts and there is no face/photo upload, so an interviewer can't be made to
look like a real person (no impersonation / deepfakes), and every combination renders.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SkinTone = Literal["light", "fair", "medium", "olive", "tan", "deep"]
HairStyle = Literal[
    "short",
    "buzz",
    "side_part",
    "long_straight",
    "long_wavy",
    "bob",
    "bun",
    "ponytail",
    "curly",
    "bald",
]
HairColor = Literal["black", "dark_brown", "brown", "auburn", "blonde", "gray"]
FacialHair = Literal["none", "stubble", "beard", "mustache"]
Eyewear = Literal["none", "round", "square"]
Outfit = Literal["suit", "blazer", "shirt", "polo", "sweater", "hoodie"]
OutfitColor = Literal[
    "navy", "charcoal", "black", "white", "light_blue", "burgundy", "beige", "green"
]
Accessory = Literal["none", "headset", "lanyard", "earrings"]
Age = Literal["young", "adult", "senior"]
Scene = Literal[
    "modern_office",
    "meeting_room",
    "home_office",
    "japanese_office",
    "coworking",
    "plain_light",
    "plain_dark",
]
Demeanor = Literal["warm", "neutral", "serious"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AvatarSpec(_Strict):
    skin_tone: SkinTone = "medium"
    hair_style: HairStyle = "short"
    hair_color: HairColor = "black"
    facial_hair: FacialHair = "none"
    eyewear: Eyewear = "none"
    outfit: Outfit = "shirt"
    outfit_color: OutfitColor = "light_blue"
    accessory: Accessory = "none"
    age: Age = "adult"


class InterviewerAppearance(_Strict):
    # illustrated: rendered in the browser (zero server cost, scales with users).
    # provider_video: photoreal talking-head from an avatar vendor via the agent (phase 2).
    renderer: Literal["illustrated", "provider_video"] = "illustrated"
    avatar: AvatarSpec = Field(default_factory=AvatarSpec)
    background: Scene = "modern_office"
    demeanor: Demeanor = "neutral"


class BackgroundSpec(_Strict):
    mode: Literal["none", "blur", "scene", "image"] = "none"
    blur_radius: int = Field(10, ge=2, le=20)
    scene: Scene | None = None  # built-in illustrated scene as virtual background
    image_id: str | None = None  # user-uploaded image (POST /appearance/backgrounds)

    @model_validator(mode="after")
    def _consistent(self) -> "BackgroundSpec":
        if self.mode == "scene" and not self.scene:
            raise ValueError("background.mode=scene requires background.scene")
        if self.mode == "image" and not self.image_id:
            raise ValueError("background.mode=image requires background.image_id")
        return self


class TouchUp(_Strict):
    """Light & colour correction applied to the camera before publishing (not face
    reshaping): helps with dark rooms and cold webcams."""

    brightness: float = Field(0.0, ge=-0.3, le=0.3)
    contrast: float = Field(0.0, ge=-0.3, le=0.3)
    warmth: float = Field(0.0, ge=-0.3, le=0.3)


class CandidateAppearance(_Strict):
    video_mode: Literal["camera", "avatar", "audio_only"] = "camera"
    avatar: AvatarSpec | None = None  # used when video_mode=avatar (privacy option)
    avatar_background: Scene = "plain_light"
    background: BackgroundSpec = Field(default_factory=BackgroundSpec)
    touch_up: TouchUp = Field(default_factory=TouchUp)
    mirror_self_view: bool = True  # self-view only; the published video is never mirrored

    @model_validator(mode="after")
    def _avatar_mode(self) -> "CandidateAppearance":
        if self.video_mode == "avatar" and self.avatar is None:
            self.avatar = AvatarSpec()
        return self


Target = Literal["interviewer", "candidate"]


class PresetIn(_Strict):
    target: Target
    name: str = Field(min_length=1, max_length=60)
    # Interviewer presets can be tied to one expert ("my Tanaka-san look").
    persona: str | None = None
    is_default: bool = False
    config: dict

    def parsed(self) -> InterviewerAppearance | CandidateAppearance:
        model = InterviewerAppearance if self.target == "interviewer" else CandidateAppearance
        return model.model_validate(self.config)


class PresetPatch(_Strict):
    name: str | None = Field(None, min_length=1, max_length=60)
    is_default: bool | None = None
    config: dict | None = None


class PresetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    target: str
    name: str
    persona: str | None
    is_default: bool
    config: dict


class BackgroundImageOut(BaseModel):
    id: str
    width: int
    height: int
    size_bytes: int
    url: str  # short-lived signed URL (browser loads it as the virtual background)


class AppearancePatch(_Strict):
    interviewer: InterviewerAppearance | None = None
    candidate: CandidateAppearance | None = None


class ResolvedAppearance(BaseModel):
    interviewer: InterviewerAppearance
    candidate: CandidateAppearance
    candidate_background_url: str | None = None
