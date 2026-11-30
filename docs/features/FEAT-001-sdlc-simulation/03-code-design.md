---
feature: FEAT-001
title: Mô phỏng quy trình SDLC (SDLC Simulation)
phase: code-design
status: in-review
owner: code-designer
approved_by:
approved_at:
---

# FEAT-001 — Mô phỏng quy trình SDLC: Code design

## 1. Danh sách file
| File | Mới/Sửa | Nội dung |
|---|---|---|
| `backend/app/db/models.py` | Sửa | `SdlcSession` |
| `backend/alembic/versions/0005_sdlc_simulation.py` | Mới | bảng `sdlc_sessions` |
| `backend/app/modules/sdlc/service.py` | Mới | schema LLM, `ROLE_STAGES`, chấm điểm, `SdlcService`, `session_out()` |
| `backend/app/modules/sdlc/router.py` | Mới | 5 endpoint |
| `backend/app/main.py` | Sửa | đăng ký router |
| `backend/app/llm/fake.py` | Sửa | responder `sdlc.scenario`, `sdlc.stakeholder`, `sdlc.score_stage`, `sdlc.report` |
| `backend/tests/test_sdlc.py` | Mới | test API theo AC |
| `frontend/packages/core/src/api/features.ts` | Sửa | type + `ai.sdlc*` |
| `frontend/packages/core/src/screens/ai/SdlcScreen.vue` | Mới | danh sách/tạo + phiên |
| `frontend/packages/core/src/i18n/features.ts` | Sửa | `ai.sdlc.*`, `ai.nav.sdlc` |
| `frontend/packages/core/src/nav.ts` | Sửa | `ToolName` thêm `sdlc` |
| `frontend/apps/web/src/{router.ts,App.vue,main.ts}` | Sửa | `/sdlc`, `/sdlc/:id`, sidebar |
| `frontend/apps/mobile/src/{router.ts,main.ts,pages/ProfilePage.vue}` | Sửa | route `tool(...)`, mục Công cụ AI |
| `frontend/packages/core/src/screens/ai/PracticeHubScreen.vue` | Sửa | thẻ công cụ |
| `frontend/e2e/sdlc.mjs` | Mới | E2E web |

## 2. API contract
```http
POST /sdlc                                   201
GET  /sdlc                                   200  [session…] mới nhất trước
GET  /sdlc/{id}                              200 | 404
POST /sdlc/{id}/ask                          200 | 404 | 409 (hết lượt / sai pha) | 422
POST /sdlc/{id}/stages/{key}/submit          200 | 404 | 409 (không phải pha active) | 422
```
```jsonc
// POST /sdlc
{ "role": "backend|frontend|fullstack|qa|ba", "level": "junior|mid|senior", "language": "vi", "jd_id": null }
// session (session_out) — KHÔNG có scenario.hidden khi status != completed
{
  "id": "…", "role": "backend", "level": "mid", "language": "vi", "status": "active",
  "scenario": { "title": "…", "brief": "…", "context": "…", "stakeholder": "Chị Mai — Product Owner",
                "coding": { "function_name": "…", "prompt": "…", "starter_code": "…", "tests": [{"args": [], "expected": 0}] } },
  "stages": [ { "key": "requirements", "status": "active|locked|done", "result": null | StageResult } ],
  "chat": [ { "role": "user|stakeholder", "text": "…" } ],
  "questions_left": 12,
  "report": null | { "overall": 3.6, "readiness": "meets|close|below", "summary": "…", "next_steps": ["…"] },
  "hidden": null | { "facts": […], "test_checklist": […], "design_rubric": […], "deploy_rubric": […] },
  "created_at": "…"
}
// StageResult
{ "score": 1-5, "strengths": [], "gaps": [], "feedback": "…",
  "metric": { "name": "discovery|coverage|tests_passed|null", "value": 0.0-1.0 },
  "revealed": [ "text của sự thật / mục checklist bị bỏ sót" ] }
// POST /sdlc/{id}/ask  { "message": "1..1000 ký tự" } → { "reply": "…", "questions_left": 14 }
// POST …/submit { "text": "20..8000", "code": "≤20000 (implement)", "run_result": {passed,total,…} } → session
```

## 3. Data model & migration
```python
class SdlcSession(IdMixin, TimestampMixin, Base):
    __tablename__ = "sdlc_sessions"
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    role: Mapped[str] = mapped_column(String(16))
    level: Mapped[str] = mapped_column(String(16))
    language: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(16), default="active")
    scenario: Mapped[dict] = mapped_column(JSONType)          # {public…, hidden: {…}}
    stages: Mapped[list] = mapped_column(JSONType, default=list)
    chat: Mapped[list] = mapped_column(JSONType, default=list)
    discovered: Mapped[list] = mapped_column(JSONType, default=list)
    questions_used: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    report: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
```
Migration `0005` (down_revision `0004`): `create_table` + index `ix_sdlc_sessions_user_id`.

## 4. Prompt / LLM
| Task | Tier | Output schema | FakeLLM |
|---|---|---|---|
| `sdlc.scenario` | smart | `Scenario` (title, brief, context, stakeholder, facts[6–10]{id,text,category}, test_checklist[6–12]{id,text,kind}, design_rubric, deploy_rubric, coding{function_name,prompt,starter_code,tests}) | kịch bản "đặt lịch khám" cố định, hàm `countAvailableSlots` |
| `sdlc.stakeholder` | fast | `StakeholderReply` {reply, revealed_fact_ids} | mở sự thật có từ khoá trùng với câu hỏi |
| `sdlc.score_stage` | smart | `StageScore` {score 1–5, strengths, gaps, feedback, covered_ids} | điểm theo độ dài + `covered_ids` theo từ khoá |
| `sdlc.report` | smart | `Report` {summary, next_steps ≤3} | cố định |

Công thức (tất định, `service.py`):
- requirements: `round(0.5·llm + 0.5·(1 + 4·discovered/len(facts)))`
- test_cases: `round(0.5·llm + 0.5·(1 + 4·covered/len(checklist)))` với `covered_ids ∩ checklist`
- implement: `round(0.5·llm + 0.5·(1 + 4·passed/total))` (không có run_result → chỉ LLM)
- overall: trung bình, 1 chữ số; readiness: ≥ ngưỡng level → meets, ≥ ngưỡng − 0.5 → close, còn lại below (ngưỡng junior 2.5, mid 3.2, senior 3.8).

## 5. Frontend
| Thành phần | Vị trí | Ghi chú |
|---|---|---|
| `SdlcScreen.vue` (prop `id?`) | `screens/ai/` | không id: form tạo + danh sách; có id: stepper pha, chat (pha requirements), textarea pha văn bản, `CodePanel`-like editor cho implement (dùng `runTests`), kết quả pha, báo cáo, phần ẩn sau khi xong |
| API | `api/features.ts` | `SdlcSession`, `ai.sdlcCreate/List/Get/Ask/Submit` |
| Web | `/sdlc`, `/sdlc/:id` | sidebar "Mô phỏng SDLC" |
| Mobile | `tool('/sdlc')`, `tool('/sdlc/:id')` | Tài khoản → Công cụ AI |

## 6. Kế hoạch triển khai
| # | Task | AC | Agent |
|---|---|---|---|
| T1 | Model + migration 0005 | AC-1 | backend-implementer |
| T2 | Schema LLM + FakeLLM responders | AC-1, AC-4, AC-7–9, AC-12 | backend-implementer |
| T3 | Service create/list/get + `session_out` | AC-1–3, AC-13, AC-14 | backend-implementer |
| T4 | ask (stakeholder) | AC-4–6 | backend-implementer |
| T5 | submit + chấm + mở khoá + báo cáo | AC-7–12 | backend-implementer |
| T6 | API client + i18n + SdlcScreen + routes web/mobile | AC-15 | frontend-implementer |
| T7 | Test API + E2E có marker | tất cả | test-designer |

## 7. Feature flag & tương thích ngược
Chỉ thêm bảng và endpoint mới → không ảnh hưởng client cũ. Migration chỉ "expand". Flag `SDLC_ENABLED` để ngỏ cho phase sau (chưa cần ở MVP vì tính năng tách biệt).
