---
feature: {{FEATURE}}
title: {{TITLE}}
phase: test-plan
status: draft
owner: test-designer
approved_by:
approved_at:
---

# {{FEATURE}} — {{TITLE}}: Test plan

## 1. Chiến lược
| Mức | Công cụ | Phạm vi |
|---|---|---|
| Unit / API | pytest + httpx (FakeLLM) | logic, contract, phân quyền |
| E2E | puppeteer (frontend/e2e) | hành trình người dùng web + mobile |
| Phi chức năng | TODO | hiệu năng / bảo mật |

## 2. Test cases
<!-- Cột 2 liệt kê AC được kiểm. Test tự động phải có marker `{{FEATURE}}:TC-n` hoặc `{{FEATURE}}:AC-n`. -->
| TC | AC | Mức | Bước | Kết quả mong đợi | Tự động |
|---|---|---|---|---|---|
| TC-1 | AC-1 | API | TODO | TODO | backend/tests/test_x.py |

## 3. Dữ liệu test & môi trường
TODO

## 4. Tiêu chí dừng / pass
- 100% AC có ≥ 1 TC tự động (`python3 tools/sdlc/sdlc.py trace {{FEATURE}} --strict`)
- 0 lỗi mức Critical/High mở; toàn bộ suite backend + typecheck + build xanh
