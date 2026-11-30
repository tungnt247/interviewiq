# E2E (Chrome headless, puppeteer-core)

Backend thật + LLM giả lập, DB mới:

```bash
cd backend && DATABASE_URL=sqlite+aiosqlite:////tmp/e2e/e2e.db STORAGE_LOCAL_DIR=/tmp/e2e/blobs make dev
cd frontend && npm run dev:web & npm run dev:mobile &
mkdir -p /tmp/e2e/shots && cp e2e/fixtures/*.txt /tmp/e2e/   # cv.txt, jd.txt
npm i -D puppeteer-core
node e2e/web.mjs        # hành trình chính (tạo 1 buổi đã chấm)
node e2e/features.mjs   # v0.6 — chạy sau web.mjs (cùng user)
node e2e/mobile.mjs && node e2e/mobile-ai.mjs && node e2e/sdlc.mjs   # FEAT-001
```
Ảnh chụp: `/tmp/e2e/shots`. Đường dẫn Chrome: `/usr/bin/google-chrome` (sửa trong script nếu khác).
