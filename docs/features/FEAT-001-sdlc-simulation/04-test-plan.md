---
feature: FEAT-001
title: Mô phỏng quy trình SDLC (SDLC Simulation)
phase: test-plan
status: in-review
owner: test-designer
approved_by:
approved_at:
---

# FEAT-001 — Mô phỏng quy trình SDLC: Test plan

## 1. Chiến lược
| Mức | Công cụ | Phạm vi |
|---|---|---|
| Unit | pytest | công thức `blend`, `readiness` (ranh giới) |
| API | pytest + httpx, FakeLLM tất định | toàn bộ AC-1…AC-14, gồm phân quyền, giới hạn, rò rỉ dữ liệu ẩn |
| E2E | puppeteer (`frontend/e2e/sdlc.mjs`) | AC-15: hành trình QA đầy đủ trên web, pha implement với runner trong trình duyệt, màn hình mobile |
| Migration | Alembic trên Postgres 16 | upgrade → downgrade base → upgrade (CI job `backend`) |

FakeLLM stakeholder mở sự thật khi câu hỏi trùng từ khoá → kiểm được tỉ lệ khai thác mà không cần LLM thật. Chất lượng chấm của LLM thật **không** nằm trong phạm vi test tự động (xem rủi ro).

## 2. Test cases
| TC | AC | Mức | Bước | Kết quả mong đợi | Tự động |
|---|---|---|---|---|---|
| TC-1 | AC-1 | API | Tạo phiên với role backend / qa / ba | Danh sách pha đúng theo vai trò; pha đầu active; 15 câu hỏi | `test_create_session_stages_by_role` |
| TC-2 | AC-3 | API | role/level sai; `jd_id` của người khác; JD của mình | 422; 404; 201 | `test_create_validation_and_foreign_jd` |
| TC-3 | AC-2 | API | Quét mọi phản hồi (tạo, xem, danh sách, hỏi kiểu prompt-injection, sau khi nộp requirements) tìm chuỗi sự thật/checklist/rubric | Không có chuỗi ẩn; checklist không lộ khi mới xong requirements; `hidden = null` | `test_hidden_data_never_leaks_before_completion` |
| TC-4 | AC-4 | API | Hỏi về giới hạn lượt khám; hỏi câu 1001 ký tự | Trả lời có "16 lượt", không trả id sự thật, chat lưu 2 tin; 422 | `test_stakeholder_answers_from_facts_and_records_chat` |
| TC-5 | AC-5 | API | Hỏi 15 câu rồi câu 16 | 409, chat không đổi, `questions_left = 0` | `test_question_limit` |
| TC-6 | AC-6, AC-10, AC-11 | API | Nộp pha còn khoá; nộp quá ngắn / quá dài; nộp requirements; nộp lại; hỏi sau requirements | 409; 422; pha kế active; 409; 409 | `test_stage_order_and_validation` |
| TC-7 | AC-7 | API | Hai phiên: không hỏi vs hỏi 7 câu, cùng bài nộp | discovery 0 vs ≥ 0.7; điểm cao hơn; số sự thật bị mở ít hơn | `test_requirements_score_uses_discovery_and_reveals_missed` |
| TC-8 | AC-8 | API | Nộp code đúng (4/4) và sai (0/4); code > 20 000 ký tự | `tests_passed` 1.0 vs 0.0, điểm cao hơn; 422 | `test_implement_score_reflects_tests_passed` |
| TC-9 | AC-9 | API | Nộp 3 test case | coverage 0 < x < 1; mục NFR bị bỏ sót được mở; mục đã có không bị mở | `test_test_cases_coverage_reveals_missed_checklist` |
| TC-10 | AC-12 | API | BA nộp đủ 3 pha | `completed`, overall = trung bình 1 chữ số, readiness hợp lệ, ≤ 3 bước, `hidden` được mở | `test_report_after_last_stage` |
| TC-11 | AC-13, AC-14 | API | Người B xem/hỏi/nộp phiên của A; A xem danh sách | 404 ×3; chỉ phiên của A, mới nhất trước | `test_ownership_and_listing` |
| TC-12 | AC-15 | E2E | Web: tạo phiên QA → hỏi 2 câu → nộp 3 pha → báo cáo; phiên backend tới implement → chạy test → nộp; mobile: tạo phiên → stepper | Không lỗi console; "Còn 13 câu hỏi"; "4/4 test đạt"; báo cáo hiện | `frontend/e2e/sdlc.mjs` |

Marker: test API mang `FEAT-001:AC-n` + `FEAT-001:TC-n`; E2E mang `// @ac FEAT-001:AC-15` (TC-12 tham chiếu qua AC).

## 3. Dữ liệu test & môi trường
FakeLLM: kịch bản "đặt lịch khám" cố định (7 sự thật, 6 mục checklist, hàm `countAvailableSlots` với 4 test). SQLite cho API test, Postgres 16 cho migration. E2E: API `LLM_PROVIDER=fake` + Vite dev server (web 5173, mobile 5174).

## 4. Tiêu chí dừng / pass
- `python3 tools/sdlc/sdlc.py trace FEAT-001 --strict` không còn gap
- Backend suite, lint, typecheck, build, `sdlc.mjs` xanh; 0 lỗi console
