---
feature: FEAT-001
title: Mô phỏng quy trình SDLC (SDLC Simulation)
phase: test-report
status: in-review
owner: qa-runner
approved_by:
approved_at:
---

# FEAT-001 — Mô phỏng quy trình SDLC: Test report

Ngày chạy: 2026-11-28 · môi trường: sandbox Linux, Python 3.12, Node 22, Chrome headless, Postgres 16 (migration), LLM giả lập.

## 1. Kết quả
| Suite | Lệnh | Kết quả |
|---|---|---|
| Backend (toàn bộ) | `cd backend && pytest -q` | ✅ 81 passed (14 test mới của FEAT-001) |
| Lint | `ruff check . && ruff format --check .` | ✅ |
| Migration Postgres 16 | `alembic upgrade head && alembic downgrade base && alembic upgrade head` | ✅ 0001 → 0005 lên/xuống/lên |
| Frontend | `npm run typecheck && npm run build` | ✅ 0 lỗi, build web + mobile |
| E2E FEAT-001 | `node e2e/sdlc.mjs` | ✅ QA đi hết 3 pha → báo cáo; backend tới implement, 4/4 test, điểm "Test đạt 100%"; mobile hiển thị stepper; 0 lỗi console |
| E2E hồi quy | `web.mjs`, `features.mjs`, `mobile.mjs`, `mobile-ai.mjs` (DB mới) | ✅ tất cả bước ok, 0 lỗi console |

## 2. Traceability
## Traceability FEAT-001-sdlc-simulation

| AC | Test cases | Automated tests |
|---|---|---|
| AC-1 | TC-1 | backend/tests/test_sdlc.py |
| AC-2 | TC-3 | backend/tests/test_sdlc.py |
| AC-3 | TC-2 | backend/tests/test_sdlc.py |
| AC-4 | TC-4 | backend/tests/test_sdlc.py |
| AC-5 | TC-5 | backend/tests/test_sdlc.py |
| AC-6 | TC-6 | backend/tests/test_sdlc.py |
| AC-7 | TC-7 | backend/tests/test_sdlc.py |
| AC-8 | TC-8 | backend/tests/test_sdlc.py |
| AC-9 | TC-9 | backend/tests/test_sdlc.py |
| AC-10 | TC-6 | backend/tests/test_sdlc.py |
| AC-11 | TC-6 | backend/tests/test_sdlc.py |
| AC-12 | TC-10 | backend/tests/test_sdlc.py |
| AC-13 | TC-11 | backend/tests/test_sdlc.py |
| AC-14 | TC-11 | backend/tests/test_sdlc.py |
| AC-15 | TC-12 | frontend/e2e/sdlc.mjs |

## 3. Lỗi phát hiện
| ID | Mức | Mô tả | Trạng thái |
|---|---|---|---|
| D-1 | Low | Test đơn vị ban đầu kỳ vọng `readiness(2.0, junior) = below`, nhưng spec (≥ ngưỡng − 0.5 → close) cho `close` — lỗi ở test, không ở code | Đã sửa test, thêm ca 1.9 → below |
| D-2 | Medium | Hai request `ask` đồng thời có thể vượt giới hạn 15 câu | Đã sửa: khoá dòng (`SELECT … FOR UPDATE`) khi hỏi/nộp |
| D-3 | Medium | Lịch sử hội thoại đưa vào prompt chưa bọc như dữ liệu | Đã sửa: bọc `untrusted("conversation_so_far")` |

## 4. Chưa kiểm thử / rủi ro còn lại
- Chất lượng kịch bản, độ "kín miệng" của stakeholder và độ ổn định điểm với **LLM thật** — cần bộ đánh giá offline (10 kịch bản, so với chấm của mentor) trước khi mở cho mọi người dùng.
- Khoá dòng chỉ có tác dụng trên Postgres (SQLite bỏ qua) — chưa có test tải đồng thời.
- Nhận giọng nói (MicButton) trong pha nộp bài chưa test với micro thật.
- Hiệu năng NFR-2 (p95) chưa đo với provider thật.
