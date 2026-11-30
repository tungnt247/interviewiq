import io
import re
from pathlib import Path
from typing import get_args

from PIL import Image

from app.appearance import schemas as sc
from app.appearance.defaults import PERSONA_LOOKS, STYLE_DEMEANOR, persona_default
from app.interviewers.personas import PERSONAS
from app.interviewers.styles import STYLES
from tests.conftest import CV_TEXT, JD_TEXT, auth, upload

SPEC_TS = (
    Path(__file__).resolve().parents[2]
    / "frontend"
    / "packages"
    / "core"
    / "src"
    / "avatar"
    / "spec.ts"
)


def _png(w=800, h=600, exif=False) -> bytes:
    img = Image.new("RGB", (w, h), (40, 120, 200))
    buf = io.BytesIO()
    if exif:
        ex = Image.Exif()
        ex[0x010F] = "SecretCam"  # Make
        img.save(buf, format="JPEG", exif=ex)
    else:
        img.save(buf, format="PNG")
    return buf.getvalue()


async def _qs(client, h):
    cv = await upload(client, h, "cv", CV_TEXT)
    jd = await upload(client, h, "jd", JD_TEXT)
    return (
        await client.post(
            "/question-sets",
            headers=h,
            json={"cv_id": cv["id"], "jd_id": jd["id"], "style": "stress"},
        )
    ).json()


# ------------------------------------------------------------------ contract
def test_frontend_spec_in_sync():
    """Backend enums == frontend renderer keys, so every API value renders."""
    ts = SPEC_TS.read_text()

    def ts_list(name: str) -> list[str]:
        body = re.search(rf"export const {name} = \[(.*?)\] as const", ts, re.S).group(1)
        return re.findall(r"'([a-z_]+)'", body)

    pairs = {
        "SKIN_TONES": sc.SkinTone,
        "HAIR_STYLES": sc.HairStyle,
        "HAIR_COLORS": sc.HairColor,
        "FACIAL_HAIR": sc.FacialHair,
        "EYEWEAR": sc.Eyewear,
        "OUTFITS": sc.Outfit,
        "OUTFIT_COLORS": sc.OutfitColor,
        "ACCESSORIES": sc.Accessory,
        "AGES": sc.Age,
        "BACKGROUNDS": sc.Scene,
        "DEMEANORS": sc.Demeanor,
    }
    for ts_name, lit in pairs.items():
        assert ts_list(ts_name) == list(get_args(lit)), ts_name


def test_every_persona_has_a_look_and_style_a_demeanor():
    assert set(PERSONA_LOOKS) == set(PERSONAS)
    assert set(STYLE_DEMEANOR) == set(STYLES)
    look = persona_default("jp_client_pm", "stress")
    assert look.background == "japanese_office" and look.demeanor == "serious"


async def test_options_catalog(client):
    opts = (await client.get("/appearance/options")).json()
    assert [o["key"] for o in opts["avatar"]["hair_style"]] == list(get_args(sc.HairStyle))
    assert opts["avatar"]["outfit"][0]["label"] == {"vi": "Vest & cà vạt", "en": "Suit & tie"}
    assert {o["key"] for o in opts["video_modes"]} == {"camera", "avatar", "audio_only"}


# ------------------------------------------------------------------ interview snapshot
async def test_interview_gets_persona_look_and_style_demeanor(client):
    h = await auth(client, "ap1")
    qs = await _qs(client, h)  # backend_architect, style=stress
    iv = (await client.post("/interviews", headers=h, json={"question_set_id": qs["id"]})).json()
    look = (await client.get(f"/interviews/{iv['id']}/appearance", headers=h)).json()
    assert look["interviewer"]["avatar"]["eyewear"] == "square"  # Hoàng Minh's default
    assert look["interviewer"]["demeanor"] == "serious"  # stress style
    assert look["candidate"]["video_mode"] == "camera"


async def test_resolution_order_explicit_preset_default(client):
    h = await auth(client, "ap2")
    qs = await _qs(client, h)
    mine = {
        "avatar": {"hair_style": "bun", "outfit": "suit"},
        "background": "meeting_room",
        "demeanor": "warm",
    }
    # default preset scoped to this expert wins over the expert's own look
    p = (
        await client.post(
            "/appearance/presets",
            headers=h,
            json={
                "target": "interviewer",
                "name": "Mine",
                "persona": "backend_architect",
                "is_default": True,
                "config": mine,
            },
        )
    ).json()
    iv = (await client.post("/interviews", headers=h, json={"question_set_id": qs["id"]})).json()
    assert iv["interviewer_appearance"]["avatar"]["hair_style"] == "bun"
    # …but not for a different expert
    iv2 = (
        await client.post(
            "/interviews", headers=h, json={"question_set_id": qs["id"], "persona": "hr_talent"}
        )
    ).json()
    hr_look = iv2["interviewer_appearance"]["avatar"]
    assert (hr_look["outfit"], hr_look["accessory"]) == ("blazer", "lanyard")  # Thu Hà's own
    # explicit config beats everything
    iv3 = (
        await client.post(
            "/interviews",
            headers=h,
            json={
                "question_set_id": qs["id"],
                "interviewer_preset_id": p["id"],
                "interviewer_appearance": {"avatar": {"hair_style": "curly"}},
            },
        )
    ).json()
    assert iv3["interviewer_appearance"]["avatar"]["hair_style"] == "curly"


async def test_presets_crud_defaults_and_scoping(client):
    a, b = await auth(client, "ap3"), await auth(client, "ap3b")
    cfg = {"video_mode": "camera", "background": {"mode": "blur", "blur_radius": 14}}
    p1 = (
        await client.post(
            "/appearance/presets",
            headers=a,
            json={"target": "candidate", "name": "Blur", "is_default": True, "config": cfg},
        )
    ).json()
    p2 = (
        await client.post(
            "/appearance/presets",
            headers=a,
            json={
                "target": "candidate",
                "name": "Avatar",
                "is_default": True,
                "config": {"video_mode": "avatar"},
            },
        )
    ).json()
    presets = (await client.get("/appearance/presets?target=candidate", headers=a)).json()
    assert [x["is_default"] for x in presets] == [False, True]  # only one default
    assert p2["config"]["avatar"]["hair_style"] == "short"  # avatar mode filled in
    assert (await client.get("/appearance/presets", headers=b)).json() == []
    assert (
        await client.patch(f"/appearance/presets/{p1['id']}", headers=b, json={"name": "x"})
    ).status_code == 404
    r = await client.patch(
        f"/appearance/presets/{p1['id']}",
        headers=a,
        json={"config": {"background": {"mode": "blur", "blur_radius": 50}}},
    )
    assert r.status_code == 422
    assert (await client.delete(f"/appearance/presets/{p1['id']}", headers=a)).status_code == 204


async def test_schema_validation(client):
    h = await auth(client, "ap4")
    bad = [
        {"target": "candidate", "name": "x", "config": {"background": {"mode": "image"}}},
        {"target": "candidate", "name": "x", "config": {"touch_up": {"brightness": 2}}},
        {"target": "interviewer", "name": "x", "config": {"avatar": {"hair_style": "mohawk"}}},
        {"target": "interviewer", "name": "x", "config": {"face_photo": "data:..."}},
        {"target": "candidate", "name": "x", "persona": "hr_talent", "config": {}},
    ]
    for body in bad:
        assert (
            await client.post("/appearance/presets", headers=h, json=body)
        ).status_code == 422, body


# ------------------------------------------------------------------ virtual backgrounds
async def test_background_upload_strips_metadata_and_signs_urls(client):
    a, b = await auth(client, "ap5"), await auth(client, "ap5b")
    r = await client.post(
        "/appearance/backgrounds",
        headers=a,
        files={"file": ("room.jpg", _png(4000, 2000, exif=True), "image/jpeg")},
    )
    assert r.status_code == 201, r.text
    img = r.json()
    assert (img["width"], img["height"]) == (1920, 960)  # downscaled

    url = img["url"]
    got = await client.get(url)  # no auth header — signature only
    assert got.status_code == 200 and got.headers["content-type"] == "image/jpeg"
    assert not Image.open(io.BytesIO(got.content)).getexif()  # EXIF/GPS stripped
    assert (await client.get(url.replace("sig=", "sig=0"))).status_code == 404
    expired = re.sub(r"exp=\d+", "exp=1", url)
    assert (await client.get(expired)).status_code == 404

    # Another user can't reference it…
    qs_b = await _qs(client, b)
    r = await client.post(
        "/interviews",
        headers=b,
        json={
            "question_set_id": qs_b["id"],
            "candidate_appearance": {"background": {"mode": "image", "image_id": img["id"]}},
        },
    )
    assert r.status_code == 404
    # …the owner can, and gets a signed URL back.
    qs_a = await _qs(client, a)
    iv = (
        await client.post(
            "/interviews",
            headers=a,
            json={
                "question_set_id": qs_a["id"],
                "candidate_appearance": {"background": {"mode": "image", "image_id": img["id"]}},
            },
        )
    ).json()
    look = (await client.get(f"/interviews/{iv['id']}/appearance", headers=a)).json()
    assert "/appearance/backgrounds/" in look["candidate_background_url"]


async def test_background_rejects_non_images(client):
    h = await auth(client, "ap6")
    r = await client.post(
        "/appearance/backgrounds",
        headers=h,
        files={"file": ("x.png", b"<svg onload=alert(1)>", "image/png")},
    )
    assert r.status_code == 422
    gif = io.BytesIO()
    Image.new("RGB", (10, 10)).save(gif, format="GIF")
    r = await client.post(
        "/appearance/backgrounds", headers=h, files={"file": ("x.gif", gif.getvalue(), "image/gif")}
    )
    assert r.status_code == 422


# ------------------------------------------------------------------ live changes
async def test_patch_appearance_during_call_then_locked(client):
    h = await auth(client, "ap7")
    qs = await _qs(client, h)
    iv = (await client.post("/interviews", headers=h, json={"question_set_id": qs["id"]})).json()
    await client.post(f"/interviews/{iv['id']}/start", headers=h)  # live
    r = await client.patch(
        f"/interviews/{iv['id']}/appearance",
        headers=h,
        json={
            "candidate": {"video_mode": "audio_only"},
            "interviewer": {"avatar": {"outfit": "hoodie"}, "demeanor": "warm"},
        },
    )
    assert r.status_code == 200
    assert r.json()["candidate"]["video_mode"] == "audio_only"
    assert r.json()["interviewer"]["avatar"]["outfit"] == "hoodie"

    await client.post(f"/interviews/{iv['id']}/end", headers=h)
    r = await client.patch(
        f"/interviews/{iv['id']}/appearance",
        headers=h,
        json={"candidate": {"video_mode": "camera"}},
    )
    assert r.status_code == 409
    ev = await client.get(f"/interviews/{iv['id']}/evaluation", headers=h)
    if ev.status_code == 200:
        assert ev.json()["communication"]["video_mode"] == "audio_only"
