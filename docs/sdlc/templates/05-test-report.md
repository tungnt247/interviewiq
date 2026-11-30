---
feature: {{FEATURE}}
title: {{TITLE}}
phase: test-report
status: draft
owner: qa-runner
approved_by:
approved_at:
---

# {{FEATURE}} — {{TITLE}}: Test report

## 1. Kết quả
| Suite | Lệnh | Kết quả |
|---|---|---|
| Backend | `cd backend && pytest -q` | TODO |
| Lint | `ruff check . && ruff format --check .` | TODO |
| Frontend | `npm run typecheck && npm run build` | TODO |
| E2E | `node e2e/…` | TODO |

## 2. Traceability
<!-- dán output `python3 tools/sdlc/sdlc.py trace {{FEATURE}}` -->
TODO

## 3. Lỗi phát hiện
| ID | Mức | Mô tả | Trạng thái |
|---|---|---|---|

## 4. Chưa kiểm thử / rủi ro còn lại
TODO
