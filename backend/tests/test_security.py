"""Tenant isolation: the scaffold accepted `user_id` as a query param and its GET/DELETE
by id had no ownership check. Here identity comes only from the token."""

import jwt

from app.core.config import get_settings
from tests.conftest import CV_TEXT, JD_TEXT, auth, upload


async def test_requires_token(client):
    assert (await client.get("/interviews")).status_code == 401
    assert (
        await client.get("/interviews", headers={"Authorization": "Bearer x"})
    ).status_code == 401


async def test_users_cannot_see_each_others_data(client):
    a = await auth(client, "alice")
    b = await auth(client, "bob")
    cv = await upload(client, a, "cv", CV_TEXT)
    jd = await upload(client, a, "jd", JD_TEXT)
    qs = (
        await client.post("/question-sets", headers=a, json={"cv_id": cv["id"], "jd_id": jd["id"]})
    ).json()
    iv = (await client.post("/interviews", headers=a, json={"question_set_id": qs["id"]})).json()

    assert (await client.get(f"/documents/{cv['id']}", headers=b)).status_code == 404
    assert (await client.get(f"/question-sets/{qs['id']}", headers=b)).status_code == 404
    assert (await client.get(f"/interviews/{iv['id']}", headers=b)).status_code == 404
    assert (await client.delete(f"/interviews/{iv['id']}", headers=b)).status_code == 404
    assert (
        await client.post(f"/interviews/{iv['id']}/realtime-token", headers=b)
    ).status_code == 404
    # Bob can't build a question set from Alice's documents either.
    r = await client.post("/question-sets", headers=b, json={"cv_id": cv["id"]})
    assert r.status_code == 404
    assert (await client.get("/interviews", headers=b)).json() == []

    assert (await client.delete(f"/interviews/{iv['id']}", headers=a)).status_code == 204
    assert (await client.get(f"/interviews/{iv['id']}", headers=a)).status_code == 404


async def test_realtime_token_is_room_scoped(client):
    a = await auth(client, "alice")
    cv = await upload(client, a, "cv", CV_TEXT)
    qs = (await client.post("/question-sets", headers=a, json={"cv_id": cv["id"]})).json()
    iv = (await client.post("/interviews", headers=a, json={"question_set_id": qs["id"]})).json()
    join = (await client.post(f"/interviews/{iv['id']}/realtime-token", headers=a)).json()
    s = get_settings()
    claims = jwt.decode(join["token"], s.livekit_api_secret, algorithms=["HS256"])
    assert claims["iss"] == s.livekit_api_key
    assert claims["video"]["room"] == f"interview-{iv['id']}" == join["room"]
    assert claims["video"]["roomJoin"] is True
    assert claims["sub"] == "user-alice"


async def test_upload_validation(client):
    a = await auth(client, "alice")
    r = await client.post(
        "/documents",
        headers=a,
        data={"kind": "cv"},
        files={"file": ("x.exe", b"MZ....", "application/octet-stream")},
    )
    assert r.status_code == 422
    r = await client.post(
        "/documents",
        headers=a,
        data={"kind": "cv"},
        files={"file": ("x.txt", b"too short", "text/plain")},
    )
    assert r.status_code == 201 and r.json()["status"] == "failed"


def test_token_audience_enforced():
    s = get_settings()
    bad = jwt.encode({"sub": "x", "aud": "other"}, s.jwt_secret, algorithm="HS256")
    from fastapi import HTTPException

    from app.core.security import decode_token

    try:
        decode_token(bad)
        raise AssertionError("expected 401")
    except HTTPException as exc:
        assert exc.status_code == 401
