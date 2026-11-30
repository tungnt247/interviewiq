---
feature: FEAT-001
title: Mô phỏng quy trình SDLC (SDLC Simulation)
phase: design
status: in-review
owner: solution-architect
approved_by:
approved_at:
---

# FEAT-001 — Mô phỏng quy trình SDLC: Solution design

## 1. Tóm tắt
Module mới `sdlc` trong monolith: một **phiên** giữ kịch bản (phần công khai + phần ẩn), trạng thái từng pha, hội thoại stakeholder và báo cáo. Mọi chấm điểm đồng bộ trong request (không cần worker: mỗi lời gọi là 1 LLM call). Frontend thêm một màn hình dùng chung web/mobile, tái dùng `CodePanel`. Rủi ro lớn nhất: lộ dữ liệu ẩn → serializer duy nhất `session_out()` quyết định trường nào được trả.

## 2. Phương án đã cân nhắc (ADR)
| Phương án | Ưu | Nhược | Quyết định |
|---|---|---|---|
| A. Bảng `sdlc_sessions`, kịch bản + pha + chat dạng JSON | 1 bảng, đọc/ghi 1 dòng, giống `onsite_loops`/`self_intros` | Khó thống kê theo pha bằng SQL | **Chọn** — thống kê để phase sau (materialized view) |
| B. Tách bảng scenario / stage / message | Chuẩn hoá, query dễ | 3 bảng + join cho một màn hình, overkill cho MVP | Bỏ |
| C. Kịch bản soạn sẵn (thư viện cố định) | Rẻ, ổn định | Lặp lại, không bám JD | Dùng LLM sinh; thư viện cố định làm fallback ở phase sau |
| D. Chấm qua worker (arq) | Không giữ request lâu | Phức tạp UI polling | Bỏ — 1 call/pha, chấp nhận 5–15 s, có spinner |

## 3. Kiến trúc
```mermaid
flowchart LR
  UI[SdlcScreen<br/>web + mobile] -->|REST| R[sdlc/router.py]
  R --> S[SdlcService]
  S -->|smart: scenario, stage score, report<br/>fast: stakeholder| L[LLMClient]
  S --> DB[(sdlc_sessions)]
  S --> D[(documents: JD, owned)]
  UI --> CP[CodePanel + Web Worker runner]
```

## 4. Luồng chính
```mermaid
sequenceDiagram
  participant U as Ứng viên
  participant API
  participant LLM
  U->>API: POST /sdlc {role, level, language, jd_id?}
  API->>LLM: sdlc.scenario (smart)
  API-->>U: đề bài công khai + pha
  loop ≤ 15 câu
    U->>API: POST /sdlc/{id}/ask
    API->>LLM: sdlc.stakeholder (fast) — facts trong system prompt, câu hỏi bọc untrusted
    API-->>U: câu trả lời (không kèm id sự thật)
  end
  U->>API: POST /sdlc/{id}/stages/requirements/submit
  API->>LLM: sdlc.score_stage (smart)
  API-->>U: điểm + sự thật bị bỏ sót (mở)
  Note over U,API: … các pha tiếp theo …
  U->>API: submit pha cuối
  API->>LLM: sdlc.report (smart)
  API-->>U: báo cáo + mở toàn bộ dữ liệu ẩn
```

## 5. Dữ liệu
Bảng `sdlc_sessions` (migration `0005`): `id, user_id (index), role, level, language, status (active|completed), scenario JSON {public…, hidden: {facts, test_checklist, design_rubric, deploy_rubric}}, stages JSON [{key, status, submission, result}], chat JSON, discovered JSON [fact_id], questions_used int default 0, report JSON null, created_at`. Cỡ ~20–60 KB/phiên. Retention theo chính sách dữ liệu người dùng chung.

## 6. Bảo mật, quyền riêng tư, lạm dụng
- User từ JWT; mọi truy vấn `WHERE user_id`; phiên người khác → 404 (AC-13).
- **Dữ liệu ẩn**: chỉ `session_out()` serialize; nó loại `scenario.hidden`, chỉ đưa `revealed` của từng pha đã nộp; khi `completed` mới thêm `hidden`. Test kiểm từng endpoint không chứa chuỗi sự thật (AC-2).
- Stakeholder: sự thật nằm trong **system prompt**, câu hỏi người dùng bọc `untrusted()`; output chỉ là `reply` + `revealed_fact_ids` (lọc theo danh sách hợp lệ); id không bao giờ trả về client.
- Giới hạn: 15 câu hỏi/phiên, độ dài nộp ≤ 8000 ký tự, code ≤ 20 000 ký tự; JD phải của chính người dùng.
- Kết quả chạy test do client gửi có thể bị sửa → chỉ chiếm 50% điểm pha implement, phần còn lại từ LLM đọc code.

## 7. Scale, chi phí & vận hành
≤ 23 LLM call/phiên (NFR-1): tạo 1 smart, hỏi ≤ 15 fast, nộp 3–6 smart, báo cáo 1 smart. Không có job nền. Log mỗi call theo `task` (đã có ở LLMClient) để theo dõi chi phí theo `sdlc.*`.

## 8. Mapping AC → thành phần
| AC | Thành phần |
|---|---|
| AC-1, AC-3 | `SdlcService.create`, `ROLE_STAGES`, `owned_document` |
| AC-2 | `session_out()` + test quét chuỗi ẩn |
| AC-4–6 | `SdlcService.ask`, `MAX_QUESTIONS` |
| AC-7–11 | `SdlcService.submit`, `score_requirements/score_tests/score_implement` |
| AC-12 | `SdlcService._finish`, `readiness()` |
| AC-13, AC-14 | `_owned()`, `list_for_user` |
| AC-15 | `SdlcScreen.vue`, routes web/mobile, i18n `ai.sdlc.*` |

## 9. Rủi ro còn lại
Chất lượng kịch bản phụ thuộc model; cần bộ đánh giá offline (10 kịch bản mẫu, so điểm với mentor) trước khi bật cho toàn bộ người dùng — đề xuất feature flag `SDLC_ENABLED` ở phase sau.
