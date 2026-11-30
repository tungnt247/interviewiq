# InterviewIQ — hướng dẫn cho Claude Code

AI interview-prep platform: CV + JD → câu hỏi → phỏng vấn giả lập đa ngôn ngữ (text/voice/video) → feedback → lộ trình, cùng bộ công cụ luyện tập AI (v0.6). Kiến trúc: `ARCHITECTURE.md`. Quy trình phát triển: `docs/sdlc/README.md`.

## Quy trình bắt buộc cho tính năng mới
Mọi tính năng đi qua `/sdlc` (requirements → design → code-design → implement → test → review → release). Tài liệu nằm ở `docs/features/FEAT-NNN-<slug>/`.
- **Không bao giờ** tự đặt `status: approved` hay chạy `sdlc.py approve` — chỉ con người duyệt (hook + permission chặn).
- Không viết code khi gate `implement` đóng: `python3 tools/sdlc/sdlc.py gate <FEAT> implement`.
- Thiết kế sai/thiếu → dừng và nêu cần sửa gì trong tài liệu, không tự đổi hướng.
- Sửa lỗi nhỏ / refactor không đổi hành vi: không cần quy trình đầy đủ, nhưng vẫn phải xanh test.

## Lệnh
| Việc | Lệnh |
|---|---|
| Backend test + lint | `cd backend && pytest -q && ruff check . && ruff format --check .` |
| Chạy API (LLM giả lập) | `cd backend && make dev` |
| Migration mới | `cd backend && make revision m="..."` (không sửa revision đã commit) |
| Frontend | `cd frontend && npm run typecheck && npm run build` · dev: `npm run dev:web` / `dev:mobile` |
| E2E | `frontend/e2e/README.md` |
| Trạng thái quy trình | `python3 tools/sdlc/sdlc.py status` · trace: `... trace <FEAT>` |

## Quy ước backend (FastAPI, async SQLAlchemy 2)
- Module: `backend/app/modules/<name>/{service.py, router.py}`, đăng ký router trong `app/main.py`.
- User **chỉ** từ JWT (`CurrentUser`); mọi query lọc `user_id`; bản ghi của người khác → 404.
- LLM qua `LLMClient` (tier `fast`/`smart`), output validate bằng Pydantic; mỗi task LLM mới cần responder tất định trong `app/llm/fake.py` (test chạy offline).
- Nội dung người dùng đưa vào prompt phải bọc như dữ liệu; dữ liệu ẩn (đáp án, rubric, bí mật kịch bản) không bao giờ trả về client trước khi nộp.
- Không đặt tên method trùng builtin (`list` → `list_for_user`). Cột NOT NULL mới cần `server_default`.
- Test mới gắn marker truy vết: `@pytest.mark.ac("FEAT-001:AC-2", "FEAT-001:TC-4")`.

## Quy ước frontend (Vue 3.5, Pinia, vue-i18n, Ionic 8 + Capacitor 7)
- Màn hình dùng chung ở `frontend/packages/core/src/screens`; không import router — dùng `useNav()`; khác biệt nền tảng qua `platform()`.
- Chuỗi giao diện trong i18n (vi + en cùng key). Web route ở `apps/web/src/router.ts`; mobile qua `apps/mobile/src/router.ts` (`tool(...)` + `ToolPage`).
- `data-test` cho phần tử E2E; bước E2E kiểm AC ghi `// @ac FEAT-xxx:AC-n`.

## Không được làm
- Push, merge, deploy, `terraform apply`, gọi `aws` CLI, đọc `.env`/secret — đều bị chặn; deploy chỉ qua GitHub Actions với người duyệt.
- Xây "copilot nhắc bài" trong phỏng vấn thật hoặc suy đoán cảm xúc/tính cách từ khuôn mặt (quyết định sản phẩm).

Trả lời người dùng bằng tiếng Việt.
