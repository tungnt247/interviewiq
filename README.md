# InterviewIQ — AI Interview Prep Platform

CV + JD → bộ câu hỏi phù hợp → phỏng vấn giả lập (video / voice / text, đa ngôn ngữ) → feedback → lộ trình ôn tập.
v0.7: quy trình phát triển có AI (Claude Code + cổng duyệt), CI/CD + AWS, **Mô phỏng SDLC**.
v0.6: luyện mỗi ngày (mastery + ôn ngắt quãng), retake, gia sư lộ trình, kho STAR, onsite nhiều vòng, phỏng vấn hội đồng, live coding, phân tích phong thái on-device, phòng lab Comtor, CV Doctor, tự giới thiệu, tổ chức & mentor.
Thiết kế chi tiết: **[ARCHITECTURE.md](./ARCHITECTURE.md)**.

## Chạy nhanh (không cần hạ tầng, LLM giả lập)

```bash
cd backend
pip install -e ".[dev]"
make dev            # http://localhost:8000/docs
make test           # 81 tests: e2e, comtor, bảo mật, persona/style, roadmap.sh, ngoại hình, AI features, SDLC sim
alembic upgrade head  # Postgres: migration 0001 → 0005
```

## Phát triển với AI (Claude Code)

```bash
claude                                  # trong thư mục repo — đọc CLAUDE.md + .claude/
> /sdlc "Cho phép xuất báo cáo phỏng vấn ra PDF"     # tạo FEAT-00N, viết requirements, dừng chờ duyệt
python3 tools/sdlc/sdlc.py status                   # người duyệt xem trạng thái
python3 tools/sdlc/sdlc.py approve FEAT-002 requirements --by tzung
> /sdlc FEAT-002                                    # pha tiếp theo: design … implement … test … release
```
Quy trình, agent, rào chắn: [docs/sdlc/README.md](./docs/sdlc/README.md). Deploy AWS + CI/CD: [infra/README.md](./infra/README.md).

## Frontend: Web + App mobile

```bash
cd frontend && npm install
npm run dev:web       # http://localhost:5173
npm run dev:mobile    # http://localhost:5174 — app Ionic xem trên trình duyệt
cd apps/mobile && npm run android   # hoặc: npm run ios
```
Chi tiết: [frontend/README.md](./frontend/README.md).

## Stack đầy đủ (Postgres · Redis · MinIO · LiveKit · api · worker · agent)

```bash
LLM_PROVIDER=anthropic ANTHROPIC_API_KEY=sk-ant-... docker compose up --build
```

## Luồng API

```bash
TOKEN=$(curl -s localhost:8000/auth/dev-token -H 'content-type: application/json' \
  -d '{"user_id":"u1"}' | jq -r .access_token); H="Authorization: Bearer $TOKEN"

curl -s localhost:8000/documents -H "$H" -F kind=cv -F file=@cv.pdf        # → {id, status}
curl -s localhost:8000/documents -H "$H" -F kind=jd -F file=@jd.docx
curl -s localhost:8000/question-sets -H "$H" -H 'content-type: application/json' \
  -d '{"cv_id":"…","jd_id":"…","domain":"it","language":"vi","question_count":8,
       "persona":"backend_architect","style":"deep_dive"}'      # bỏ persona → tự gợi ý từ JD
# Comtor: "domain":"comtor","language":"ja","secondary_language":"vi"
curl -s localhost:8000/interviews -H "$H" -H 'content-type: application/json' \
  -d '{"question_set_id":"…","mode":"video","style":"stress"}'   # override style/persona tuỳ chọn
curl -s -X POST localhost:8000/interviews/{id}/realtime-token -H "$H"        # join LiveKit room
# text mode: POST /interviews/{id}/start, POST /interviews/{id}/messages {"content": "..."}  (SSE)
curl -s localhost:8000/interviews/{id}/evaluation -H "$H"
curl -s localhost:8000/interviews/{id}/learning-plan -H "$H"
```

| Endpoint | Mô tả |
|---|---|
| `POST /documents` · `GET /documents[/{id}]` | Upload CV/JD (PDF, DOCX, TXT, MD ≤ 10 MB), parse async |
| `POST /question-sets` · `GET /question-sets[/{id}]` | Sinh bộ câu hỏi theo CV × JD × ngành × level × ngôn ngữ |
| `POST /interviews` · `GET /interviews` · `GET/DELETE /interviews/{id}` | Tạo buổi, lịch sử (keyset `?before=`), chi tiết + transcript |
| `POST /interviews/{id}/realtime-token` | Token LiveKit cho video/voice call |
| `POST /interviews/{id}/start` · `/messages` · `/end` | Text mode (SSE) & kết thúc sớm |
| `GET /interviews/{id}/evaluation` · `/learning-plan` | Feedback & lộ trình (tự sinh sau phỏng vấn) |
| `GET /meta/languages` · `/meta/domains` | Ngôn ngữ & ngành hỗ trợ |
| `GET /meta/interviewers?domain=&language=` · `/meta/styles` | Chuyên gia phỏng vấn & style (cho picker) |
| `GET /appearance/options` · `/appearance/presets` · `/appearance/backgrounds` | Ngoại hình: catalog, mẫu đã lưu, ảnh nền |
| `GET/PATCH /interviews/{id}/appearance` | Ngoại hình của buổi phỏng vấn (đổi được giữa cuộc gọi) |

### API v0.6 — tính năng AI

| Endpoint | Mô tả |
|---|---|
| `POST /interviews/{id}/questions/{qid}/retake` · `GET …/retakes` | Trả lời lại 1 câu → chấm lại, before/after |
| `GET /skills?today=YYYY-MM-DD` · `POST /drills/today` · `POST /drills/{id}/items/{i}/answer` | Mastery theo năng lực, streak, drill 10 phút/ngày (ôn SM-2 + câu mới) |
| `POST /interviews/{id}/plan/tasks/{week:index}/quiz` · `POST /quizzes/{id}/submit` · `POST /tutor/ask` | Quiz xác nhận nhiệm vụ lộ trình (≥70%), gia sư Q&A |
| `GET/POST /stories` · `PATCH/DELETE /stories/{id}` · `POST /stories/suggest` | Kho câu chuyện STAR + gợi ý theo câu hỏi |
| `POST/GET /onsite` · `GET /onsite/{id}` · `POST /onsite/{id}/rounds/{n}/start` | Onsite nhiều vòng + báo cáo tổng |
| `POST /interviews {…, "panel": ["hr_talent"]}` | Phỏng vấn hội đồng (tối đa 2 người thêm) |
| `POST /interviews/{id}/code` · `GET …/code` | Nộp code/whiteboard trong vòng live coding |
| `POST /interviews/{id}/delivery` | Số liệu phong thái (on-device, cần `consent: true`) |
| `/interpretation/glossaries` · `/sessions` · `/sessions/{id}/items/{i}/attempts` · `/stats` | Phòng lab Comtor |
| `POST/GET /cv-doctor` | Gợi ý sửa CV có bằng chứng |
| `POST/GET /self-intro` · `POST /self-intro/{id}/attempts` | Kịch bản + chấm tự giới thiệu |
| `POST /orgs` · `POST /orgs/join` · `GET /orgs/mine` · `GET /orgs/{id}/dashboard` · `PATCH /orgs/{id}/members/{uid}` | Tổ chức (B2B) |
| `POST/GET /interviews/{id}/mentor-reviews` · `GET /orgs/{id}/mentor-reviews` · `GET /mentor-reviews/{id}` · `…/claim` · `…/comments` · `…/complete` | Mentor review |
| `POST /sdlc` · `GET /sdlc[/{id}]` · `POST /sdlc/{id}/ask` · `POST /sdlc/{id}/stages/{key}/submit` | Mô phỏng SDLC (FEAT-001): case trọn quy trình, stakeholder AI, chấm từng pha |
