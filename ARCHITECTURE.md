# InterviewIQ — Kiến trúc hệ thống (v0.7)

> AI Interview Prep Platform: Upload CV + JD → bộ câu hỏi phù hợp → phỏng vấn giả lập qua video call đa ngôn ngữ → feedback → lộ trình ôn tập.
> Giai đoạn 1: ngành **IT** và **Comtor (IT Communicator/Phiên dịch IT)**. Thiết kế sẵn để mở rộng sang ngành khác.
> v0.3: **chọn chuyên gia phỏng vấn + style phỏng vấn** (§3.6), **lộ trình ôn tập theo roadmap.sh** (§3.5).
> v0.4: **chỉnh ngoại hình người phỏng vấn & ứng viên** (§3.7).
> v0.5: **frontend Web + App mobile (iOS/Android)** (§3.8).
> v0.6: **bộ tính năng AI** — retake, mastery + drill hằng ngày, gia sư lộ trình, STAR story bank, onsite nhiều vòng, panel, live coding, phân tích phong thái on-device, Comtor lab, CV Doctor, tự giới thiệu, B2B mentor (§3.9).
> v0.7: **quy trình phát triển có AI** (Claude Code agents + cổng duyệt + truy vết AC→test), **CI/CD + hạ tầng AWS managed** (§3.10) và tính năng **Mô phỏng SDLC** — FEAT-001 đầu tiên đi qua quy trình mới (§3.11).

---

## 1. Nguyên tắc thiết kế

| Nguyên tắc | Áp dụng cụ thể |
|---|---|
| **Modular monolith trước, microservices sau** | 1 codebase, 5 module có ranh giới rõ (`documents`, `question_bank`, `interviews`, `evaluation`, `learning`). Mỗi module chỉ đọc/ghi bảng của mình → tách thành service riêng khi cần mà không sửa module khác. |
| **Stateless compute** | API pod, worker, agent đều không giữ state trong RAM. State phỏng vấn live nằm ở Redis, dữ liệu bền ở Postgres, file ở S3. → scale ngang bằng cách thêm replica. |
| **Async mọi thứ nặng** | Parse CV/JD, sinh câu hỏi, chấm điểm, lập lộ trình chạy qua job queue. API trả về ngay, client poll trạng thái. |
| **Ngành nghề = dữ liệu, không phải code** | Mỗi ngành là một *Domain Pack* (competency, loại câu hỏi, rubric, persona). Thêm ngành = thêm 1 file. |
| **Ngôn ngữ = cấu hình** | Mỗi ngôn ngữ khai báo BCP-47, đơn vị đo (từ/ký tự), tốc độ nói chuẩn, filler words, voice TTS. |
| **LLM có thể thay thế** | Port `LLMClient` + model routing theo tier (`fast` / `smart`). Có `FakeLLM` để chạy toàn bộ pipeline offline & test. |
| **Bảo mật theo mặc định** | User id chỉ lấy từ JWT; mọi query đều scope theo `user_id`; tài liệu người dùng được bọc như dữ liệu không tin cậy trong prompt. |

---

## 2. Tổng quan kiến trúc

```mermaid
flowchart LR
  subgraph Client["Vue 3 SPA"]
    UI[Dashboard / Prep / Interview Room / Results]
  end

  subgraph Edge
    GW[API Gateway / Ingress<br/>TLS · rate limit · JWT verify]
  end

  subgraph Compute["Stateless compute (K8s, HPA)"]
    API[FastAPI API pods]
    WK[Job workers<br/>arq]
    AG[Realtime interviewer agents<br/>LiveKit Agents]
  end

  subgraph Realtime
    LK[LiveKit SFU<br/>WebRTC rooms]
  end

  subgraph Data
    PG[(PostgreSQL + pgvector)]
    RD[(Redis<br/>queue · live state · locks)]
    S3[(S3 / MinIO<br/>CV, JD, recordings)]
  end

  subgraph AI["AI providers (pluggable)"]
    LLM[LLM: fast + smart tier]
    STT[Streaming STT]
    TTS[Streaming TTS]
  end

  UI -- REST / SSE --> GW --> API
  UI -- WebRTC audio/video --> LK
  AG -- joins room --> LK
  API --> PG & RD & S3
  API -- enqueue --> RD
  WK -- consume --> RD
  WK --> PG & S3 & LLM
  AG --> RD & PG
  AG --> STT & TTS & LLM
```

**3 loại tiến trình, 1 image** (`backend/Dockerfile`), chọn vai trò bằng command:

| Process | Lệnh | Scale theo |
|---|---|---|
| `api` | `uvicorn app.main:app` | RPS / CPU |
| `worker` | `arq app.workers.main.WorkerSettings` | Độ dài hàng đợi (KEDA) |
| `agent` | `python -m app.modules.interviews.realtime.agent start` | Số phòng đang live / CPU |

---

## 3. Các luồng nghiệp vụ

### 3.1 Upload CV & JD → bộ câu hỏi

```mermaid
sequenceDiagram
  participant U as User
  participant API
  participant Q as Queue (Redis)
  participant W as Worker
  participant L as LLM
  U->>API: POST /documents (cv | jd, file)
  API->>API: validate type/size, lưu S3, row status=uploaded
  API->>Q: parse_document
  API-->>U: 201 {id, status}
  W->>W: extract text (PDF/DOCX/TXT), detect language
  W->>L: extract CandidateProfile / JobProfile (fast tier)
  W->>W: status=parsed
  U->>API: POST /question-sets {cv_id, jd_id, domain, language, level}
  API->>Q: generate_question_set
  W->>L: match analysis (fit score, matched/missing skills) — fast
  W->>L: generate N questions theo domain pack + level + ngôn ngữ — smart
  W->>W: validate type/competency theo pack, lưu questions, status=ready
  U->>API: GET /question-sets/{id} (poll)
```

- **Mức độ (level)** suy ra theo thứ tự ưu tiên: user chọn → seniority trong JD → seniority trong CV.
- Câu hỏi ưu tiên: skill JD yêu cầu *và* CV có (kiểm tra độ sâu) → skill JD yêu cầu mà CV thiếu (lộ gap) → câu hỏi dự án thực tế trong CV.
- Mỗi câu hỏi có `expected_points` (ẩn với ứng viên, dùng để chấm), `follow_ups`, `difficulty 1–5`, `competency`.

### 3.2 Phỏng vấn trực tiếp (video call)

```mermaid
sequenceDiagram
  participant B as Browser
  participant API
  participant LK as LiveKit SFU
  participant A as Interviewer Agent
  participant S as InterviewService (+Redis state)
  B->>API: POST /interviews {question_set_id, mode: video}
  B->>API: POST /interviews/{id}/realtime-token
  API-->>B: {url, room: interview-{id}, token}
  B->>LK: join room (cam + mic)
  LK->>A: dispatch job (room interview-{id})
  A->>S: start() → greeting + câu hỏi 1 (persist turns)
  A->>B: TTS audio
  loop mỗi lượt
    B->>A: audio → VAD → streaming STT (final transcript)
    A->>S: answer(text) [lock per interview]
    S->>S: persist candidate turn
    S->>S: engine: follow-up hay câu tiếp? (LLM fast, prompt nhỏ)
    S->>S: persist interviewer turn, save state → commit
    A->>B: TTS audio
  end
  S->>S: done → status=completed → enqueue evaluate_interview
```

**Thiết kế "bộ não" phỏng vấn (`InterviewEngine`)**
- Engine *không phụ thuộc transport*: cùng một engine phục vụ text mode (SSE), voice và video.
- State là 1 document JSON nhỏ (`EngineState`) trong Redis, TTL 6h; có **lock theo interview** để 2 sự kiện STT trùng hoặc 2 pod không xử lý cùng 1 lượt.
- Mỗi lượt chỉ gửi cho LLM **câu hỏi hiện tại + trao đổi của câu đó** → prompt không phình theo độ dài buổi phỏng vấn (latency & chi phí ổn định).
- Lời chào / chuyển câu / kết thúc là **template theo ngôn ngữ** (0 token, 0 latency). Câu hỏi chính đã sinh sẵn → khi chuyển câu, TTS bắt đầu ngay.
- Giới hạn follow-up mỗi câu (mặc định 2). LLM lỗi/timeout → tự động "next", **không bao giờ làm treo cuộc gọi**.
- Transcript ghi **từng lượt** vào `interview_turns` (unique `interview_id, seq`) → pod chết giữa chừng không mất dữ liệu; mất state Redis thì **rehydrate** từ transcript.

**Latency budget (mục tiêu thiết kế, cần benchmark với provider thực tế)**

| Chặng | Mục tiêu |
|---|---|
| VAD phát hiện ứng viên nói xong (endpointing) | 300–600 ms |
| STT final transcript (streaming) | 150–400 ms |
| Quyết định follow-up / next (LLM fast tier, prompt < 1.5k token) | 300–800 ms |
| TTS first audio chunk (streaming) | 150–300 ms |
| **Tổng "nói xong → nghe AI đáp"** | **≈ 1–2 s** |

Tối ưu tiếp: cache audio TTS của câu hỏi chính (sinh trước khi phòng mở, key = hash(text, voice)); với câu trả lời rất dài + đã đủ ý có thể bỏ qua LLM và chuyển câu ngay.

**Đa ngôn ngữ**
- Ngôn ngữ phỏng vấn đi từ question set → interview → engine → prompt → STT/TTS (`speech.py` chọn provider theo từng ngôn ngữ qua env, ví dụ `REALTIME_STT_JA=azure`).
- Hỗ trợ sẵn: `vi`, `en`, `ja`, `zh`, `ko` (`app/i18n/languages.py`). Thêm ngôn ngữ = thêm 1 entry + template câu chào.
- Tiếng Việt hay chêm thuật ngữ tiếng Anh (code-switching) → chọn STT xử lý tốt mixed-language, và prompt chấm điểm dặn "không trừ điểm lỗi nhận dạng giọng nói hiển nhiên".

### 3.3 Comtor — phỏng vấn song ngữ

| Đặc thù | Cách xử lý |
|---|---|
| Interviewer nói ngôn ngữ khách hàng (vd. `ja`), ứng viên phải dịch sang ngôn ngữ team (vd. `vi`) | Question set có `language` + `secondary_language` (bắt buộc với domain `comtor`) |
| Bài **interpretation** | `extra.source_text`, `source_lang`, `target_lang`; engine đọc "次の内容をベトナム語に通訳してください" + đoạn nguồn |
| Chấm ngôn ngữ (ngữ pháp, keigo, từ vựng) | Prompt chấm của comtor yêu cầu `language_notes` với lỗi cụ thể |
| Competency riêng | language_proficiency, interpretation_accuracy, it_terminology, business_communication, bridging, cultural_awareness |
| STT 2 ngôn ngữ trong 1 phiên | Phase 2: bật STT multi-language hoặc chuyển ngôn ngữ STT theo loại câu hỏi (engine biết câu hiện tại đang chờ câu trả lời bằng ngôn ngữ nào) |

### 3.4 Feedback sau phỏng vấn

Job `evaluate_interview` (tự chạy khi phỏng vấn kết thúc):
1. Nhóm transcript theo câu hỏi; chấm **song song từng câu** (semaphore 4/interview để không vượt rate limit khi nhiều buổi kết thúc cùng lúc) với rubric 1–5 của domain pack, so với level mục tiêu. Mỗi câu: `score`, `evidence`, `strengths`, `improvements`, `better_answer`.
2. **Tổng hợp competency** (code, không LLM): trung bình có trọng số theo độ khó; competency chưa được hỏi = `null` (không tính là 0). Overall 0–100 theo trọng số competency của pack.
3. **Chỉ số giao tiếp** (code, không LLM): tốc độ nói (từ/phút hoặc ký tự/phút cho ja/zh), filler words theo ngôn ngữ, độ dài câu trả lời, talk ratio.
4. LLM viết **feedback tổng** + `hiring_signal`. Lưu `rubric_version` để so sánh kết quả giữa các phiên bản rubric.

### 3.5 Lộ trình & tài liệu ôn tập (theo roadmap.sh)

Job `build_learning_plan` (chạy sau evaluation):
1. **Gap analysis bằng rule** (ổn định, giải thích được): target theo level (junior 3.0, middle 3.5, senior 4.0…) so với điểm competency + skill JD thiếu trong CV. Ưu tiên high/medium/low; skill JD yêu cầu luôn lên đầu.
2. **Map gap → roadmap.sh** (`app/modules/learning/roadmaps.py`):

| Gap | Roadmap |
|---|---|
| `technical_fundamentals` | Role roadmap theo tiêu đề JD (`backend`, `frontend`, `devops`, `qa`, `full-stack`…; không khớp → roadmap của chuyên gia đã phỏng vấn) **+** skill roadmap cho từng skill JD còn thiếu (`spring-boot`, `redis`, `kubernetes`, `sql`…; ~70 alias như `k8s`, `postgres`, `vue.js`) |
| `system_design` | `system-design`, `software-design-architecture` |
| `problem_solving` | `datastructures-and-algorithms` |
| `engineering_practices` | `api-design`, `code-review`, `git-github` |
| Comtor `it_terminology` | Stage *beginner* của role roadmap dự án (học thuật ngữ, không học sâu kỹ thuật) |
| Soft skill (communication, collaboration, bridging…) | Catalog kiểm duyệt nội bộ (`learning_resources`) — roadmap.sh không phải nguồn phù hợp |

3. **Chọn stage theo điểm × level**: điểm < 2.5 hoặc chưa đánh giá → bắt đầu *beginner*; < 3.5 → *intermediate*; còn lại → *advanced*. Trần theo level: intern/fresher → beginner, junior/middle → intermediate, senior/lead → advanced. Mỗi stage là 1 *study item* (`rm:spring-boot:intermediate`) gồm checkpoint topic, link `https://roadmap.sh/<slug>`, link **Projects** (backend, frontend, devops) và **Interview Questions** (`/questions/*`, 21 bộ) khi có.
4. LLM lập kế hoạch theo tuần (~8–10h/tuần), **chỉ được dùng id trong catalog** (roadmap items + curated); id bịa bị loại.
5. **Coverage guard (code)**: mỗi gap high/medium có roadmap, và **mỗi skill JD yêu cầu** có roadmap riêng, đều phải có ít nhất 1 task — thiếu thì tự thêm vào tuần nhẹ nhất, stage thấp nhất, tiêu đề theo ngôn ngữ phỏng vấn.
6. Output thêm `plan.roadmaps` (danh sách roadmap + stage dùng) để UI hiện nút "Học & theo dõi tiến độ trên roadmap.sh", và `gaps[].roadmaps`.
7. Milestone: phỏng vấn lại với cùng JD để đo tiến bộ.

> **Bản quyền roadmap.sh:** license repo `developer-roadmap` **không cho phép** sao chép nội dung (mô tả topic, danh sách tài liệu, sơ đồ) sang sản phẩm khác, chỉ cho phép **chia sẻ link**. Vì vậy hệ thống chỉ lưu slug/tiêu đề + checkpoint topic do mình tự viết, và **dẫn người dùng sang roadmap.sh** để học & đánh dấu tiến độ. Không crawl/nhúng nội dung. Nếu muốn tích hợp sâu hơn (nhúng nội dung, sync tiến độ) cần xin phép tác giả.

Bảo trì: link Projects/Questions được xác minh 11/2026; test `test_roadmaps.py` khoá danh sách này — khi roadmap.sh thêm trang mới, cập nhật `roadmaps.py` + test. Scale phase 2: thêm `embedding` (pgvector) cho catalog curated → RAG theo ngữ nghĩa.

### 3.6 Chuyên gia phỏng vấn & style phỏng vấn

Hai trục độc lập, chọn khi tạo question set (hoặc override khi tạo interview để luyện lại cùng bộ câu hỏi với người/kiểu khác):

| | **Chuyên gia (persona)** — *ai* phỏng vấn | **Style** — phỏng vấn *thế nào* |
|---|---|---|
| Định nghĩa | `app/interviewers/personas.py` | `app/interviewers/styles.py` |
| Ảnh hưởng sinh câu hỏi | Góc nhìn chuyên môn, bối cảnh công ty, competency ưu tiên, bias loại câu hỏi | Số câu (×0.5 → ×1.75), mix loại câu hỏi, dịch độ khó ±1, độ dài câu trả lời kỳ vọng |
| Ảnh hưởng lúc phỏng vấn | Lời giới thiệu, tính cách trong prompt, **giọng TTS** (nam/nữ) | Follow-up min/max, gợi ý (hint), kiểu phản hồi (warm/neutral/none), tốc độ nói TTS |
| Ảnh hưởng feedback | Feedback tổng viết theo giọng chuyên gia | Ghi chú chấm theo style (vd. rapid-fire không đòi độ sâu) |
| Ảnh hưởng lộ trình | Roadmap ưu tiên khi JD không rõ role | — |
| **Không** ảnh hưởng | **Rubric & thang điểm** — giữ nguyên để điểm so sánh được giữa các lần luyện | |

**Chuyên gia có sẵn**

| Key | Tên | Ngành | Ngôn ngữ | Style mặc định |
|---|---|---|---|---|
| `backend_architect` | Hoàng Minh — Kiến trúc sư Backend | IT | tất cả | deep_dive |
| `frontend_lead` | Linh Trần — Trưởng nhóm Frontend | IT | tất cả | standard |
| `devops_sre` | Khoa Lê — DevOps/SRE | IT | tất cả | standard |
| `startup_cto` | David Nguyễn — CTO Startup | IT | tất cả | standard |
| `engineering_manager` | Mai Phạm — Engineering Manager | IT | tất cả | standard |
| `qa_lead` | Quân Đỗ — Trưởng nhóm QA | IT | tất cả | standard |
| `data_ai_engineer` | Sơn Vũ — Kỹ sư Data/AI | IT | tất cả | standard |
| `hr_talent` | Thu Hà — Tuyển dụng (HR) | IT, Comtor | tất cả | supportive |
| `jp_client_pm` | 田中 浩 — PM khách hàng Nhật | Comtor | ja | standard |
| `kr_client_pm` | 김민준 — PM khách hàng Hàn | Comtor | ko | standard |
| `brse_lead` | Nguyễn Thảo — Trưởng nhóm BrSE/Comtor | Comtor | tất cả | supportive |

Không chọn chuyên gia → **tự gợi ý từ JD** (keyword tiêu đề JD + level; HR chỉ khi không có ai phù hợp hơn). Chuyên gia phải hỗ trợ đúng ngành + ngôn ngữ (vd. Tanaka-san chỉ phỏng vấn tiếng Nhật) → 422 nếu sai.

**Style có sẵn**

| Key | Tên | Follow-up (min–max) | Hint | Số câu | Ghi chú |
|---|---|---|---|---|---|
| `supportive` | Thân thiện, hỗ trợ | 0–1 | ✓ | ×1 | Độ khó −1, phản hồi ấm áp |
| `standard` | Chuyên nghiệp | 0–2 | | ×1 | Mặc định |
| `deep_dive` | Đào sâu kỹ thuật | **1**–3 | | ×0.75 | Độ khó +1, luôn hỏi "tại sao/trade-off" |
| `behavioral` | Behavioral (STAR) | 0–2 | | ×1 | Mix nghiêng behavioral/experience, follow-up phần STAR còn thiếu |
| `rapid_fire` | Hỏi nhanh | 0–0 | | ×1.75 | Câu ngắn ~30s, TTS nhanh hơn |
| `stress` | Áp lực / phản biện | **1**–3 | | ×1 | Phản biện câu trả lời, *không bao giờ* công kích người; nói rõ có thể dừng bất cứ lúc nào |
| `case_study` | Tình huống thực tế | 0–3 | | ×0.5 | Mỗi câu là 1 scenario, interviewer bổ sung ràng buộc |

**Thiết kế:** phần quan trọng của style được **ép bằng code** trong `InterviewEngine` (giới hạn follow-up, follow-up bắt buộc khi câu trả lời chưa đủ dài, chặn `hint` khi style không cho, bỏ acknowledgement), LLM chỉ quyết định *trong phạm vi* style cho phép → hành vi ổn định kể cả khi LLM "trôi". Thêm chuyên gia/style mới = thêm 1 entry (+ câu framing 5 ngôn ngữ trong `templates.py` cho style).

API: `GET /meta/interviewers?domain=&language=` (tiêu đề localized, avatar key), `GET /meta/styles`; `persona`/`style` trong `POST /question-sets` và `POST /interviews`.

---

### 3.7 Ngoại hình người phỏng vấn & ứng viên

**Nguyên tắc:** mọi xử lý hình ảnh chạy **trên trình duyệt** → chi phí server = 0, scale theo số người dùng. Server chỉ lưu cấu hình (JSON nhỏ) + ảnh nền đã upload.

```mermaid
flowchart LR
  subgraph Browser
    A[AppearanceEditor.vue] -->|preset / apply| ST[useAppearanceStore]
    IV[InterviewerAvatar.vue] <-- svg --- UA[useInterviewerAvatar<br/>lip-sync theo audioLevel của agent, chớp mắt]
    CV[CandidateVideo] --> PUB[(1 LocalVideoTrack<br/>source=Camera)]
    CAM[Camera] --> TU[Touch-up canvas<br/>sáng/tương phản/ấm] --> BG[BackgroundProcessor<br/>blur · scene · ảnh] --> PUB
    AV[Avatar canvas<br/>môi theo mic] --> PUB
  end
  ST -- REST --> API[/appearance/* · /interviews/{id}/appearance/]
  PUB -- WebRTC --> LK[LiveKit]
```

**Người phỏng vấn (AI)** — avatar minh hoạ ghép từ bộ phận (`frontend/src/avatar/render.ts`, SVG 16:9):

| Thuộc tính | Giá trị |
|---|---|
| Màu da | 6 tông |
| Kiểu tóc / màu tóc | 10 kiểu / 6 màu |
| Râu, kính | không/lún phún/quai nón/ria mép · không/tròn/vuông |
| Trang phục / màu | vest & cà vạt, blazer, sơ mi, polo, áo len, hoodie / 8 màu |
| Phụ kiện, độ tuổi | tai nghe, thẻ nhân viên, bông tai · trẻ/trưởng thành/lớn tuổi |
| Phông nền | văn phòng hiện đại, phòng họp, tại nhà, văn phòng kiểu Nhật, coworking, nền sáng/tối |
| Thái độ (biểu cảm) | thân thiện / trung tính / nghiêm túc — **mặc định theo style** (stress → nghiêm túc, supportive/behavioral → thân thiện) |

- Mỗi chuyên gia có **ngoại hình mặc định** (`app/appearance/defaults.py`), khớp giới tính giọng TTS của chuyên gia.
- Môi chuyển động theo `participant.audioLevel` của agent (3 trạng thái miệng), chớp mắt ngẫu nhiên; 6 frame được cache → không render lại SVG khi nói.
- `renderer: provider_video` để dành cho avatar video chân thực từ nhà cung cấp (phase 2, gắn ở agent); hiện tại fallback sang avatar minh hoạ.
- **Không có upload khuôn mặt/ảnh cho người phỏng vấn** — chỉ ghép từ bộ phận có sẵn (enum) → không thể tạo avatar giả danh người thật (deepfake/mạo danh).

**Ứng viên** (`frontend/src/video/candidateVideo.ts`):

| Tính năng | Cách làm |
|---|---|
| Chế độ hình ảnh | `camera` · `avatar` (ẩn khuôn mặt, avatar nhép môi theo mic — riêng tư) · `audio_only` |
| Phông nền camera | Làm mờ (2–20) · phông có sẵn (7 scene, render từ SVG) · ảnh tải lên — dùng `@livekit/track-processors` (MediaPipe segmentation, WebGL) |
| Ánh sáng & màu | Độ sáng / tương phản / ấm-lạnh (±0.3) bằng canvas filter trước khi publish — chỉnh ánh sáng, **không chỉnh sửa khuôn mặt** |
| Lật ảnh tự xem | Chỉ self-view; video gửi đi luôn đúng chiều |
| Đổi giữa cuộc gọi | `PATCH /interviews/{id}/appearance` + `CandidateVideo.apply()`; một `LocalVideoTrack` duy nhất, đổi nguồn bằng `replaceTrack` → không renegotiate |

**Preset & thứ tự áp dụng khi tạo interview:** cấu hình gửi kèm > `*_preset_id` > preset mặc định của user (người phỏng vấn: preset riêng cho chuyên gia đó, rồi preset chung) > ngoại hình mặc định của chuyên gia. Ngoại hình được **snapshot** vào `interviews.interviewer_appearance / candidate_appearance` → xem lại lịch sử đúng như lúc phỏng vấn dù preset đổi sau. Khoá chỉnh sửa khi buổi phỏng vấn đã kết thúc (409).

**Ảnh nền upload** (`POST /appearance/backgrounds`): PNG/JPEG/WebP ≤ 5 MB, chặn decompression bomb (> 40 MP), **re-encode JPEG + xoá EXIF/GPS** (ảnh chụp tại nhà thường lộ vị trí), thu về ≤ 1920px, tối đa 20 ảnh/người. Trình duyệt tải ảnh làm texture WebGL nên không gửi được bearer token → dùng **URL ký HMAC, hết hạn 1h** (`/appearance/backgrounds/{id}/file?exp&sig`); prod dùng S3 presigned URL. Sai chữ ký/hết hạn → 404 (không lộ sự tồn tại). Chỉ chủ sở hữu mới tham chiếu được `image_id`.

**Ảnh hưởng tới đánh giá:** rubric không đổi. `evaluation.communication.video_mode` được ghi lại để sau này các chỉ số hình ảnh (giao tiếp mắt, tư thế) chỉ tính khi có camera thật.

API: `GET /appearance/options` (catalog + nhãn vi/en, sinh từ schema) · `GET/POST/PATCH/DELETE /appearance/presets` · `POST/GET/DELETE /appearance/backgrounds` · `GET/PATCH /interviews/{id}/appearance` · `interviewer_appearance`, `interviewer_preset_id`, `candidate_appearance`, `candidate_preset_id` trong `POST /interviews`. Schema `extra="forbid"`, mọi giá trị là enum — test `test_frontend_spec_in_sync` khoá backend ↔ `spec.ts`.

### 3.8 Frontend: Website + App mobile

**Quyết định:** Vue 3 cho cả hai, **một lõi dùng chung** (`@iq/core`: API, store, avatar, video, i18n, *toàn bộ màn hình responsive*) + **hai vỏ mỏng**: web (vue-router, sidebar) và mobile (**Ionic Vue + Capacitor** → iOS/Android). Màn hình viết một lần; mỗi tính năng mới tự có trên cả 2 nền tảng.

```mermaid
flowchart TB
  subgraph core["@iq/core (dùng chung)"]
    S[Screens responsive<br/>Login · Dashboard · Wizard · Interview · Results · Plan · Appearance]
    ST[Pinia stores] --- API[API client · SSE]
    V[LiveKit · video pipeline · avatar]
    P{{Platform adapter}}
    N{{IqNav}}
  end
  WEB["apps/web<br/>vue-router · sidebar · Wake Lock"] --> S
  MOB["apps/mobile<br/>Ionic tabs · IonPage · Capacitor plugins"] --> S
  WEB -. implements .-> P & N
  MOB -. implements .-> P & N
  MOB --> NATIVE[iOS / Android<br/>WebView + quyền camera/mic]
```

| Lựa chọn | Lý do | Đánh đổi |
|---|---|---|
| Ionic + Capacitor thay vì Flutter/React Native | Team đã dùng Vue; tái sử dụng 100% màn hình, LiveKit JS, avatar SVG, editor; 1 đội làm cả 3 nền tảng | UI WebView (không 100% native); effect WebGL nặng trên máy yếu → tắt có điều kiện |
| Screens không phụ thuộc router (`IqNav`) | Ionic cần router riêng (animation, stack) | Thêm 1 lớp trừu tượng nhỏ |
| `Platform` adapter | Khác biệt runtime gom vào 1 chỗ (storage, haptics, keep-awake, mở link, effect) | — |
| Code-split theo route, tách chunk LiveKit | Lần tải đầu web ~70 KB gzip; LiveKit (157 KB gzip) chỉ tải khi vào phòng/ngoại hình | — |

Nếu sau này cần app native thuần (hiệu năng video cao hơn), `@iq/core/api` + backend giữ nguyên; chỉ viết lại UI. Chi tiết chạy/build: `frontend/README.md`.

### 3.9 Bộ tính năng AI (v0.6)

Mục tiêu: biến buổi phỏng vấn đơn lẻ thành **vòng lặp học tập** (luyện → đo → ôn đúng chỗ → luyện lại) và mở kênh B2B. Mọi tính năng dùng chung `LLMClient` (tier fast/smart, output validate bằng Pydantic), JWT (user chỉ lấy từ token) và job idempotent.

```mermaid
flowchart LR
  IV[Interview kết thúc] --> EV[evaluate_interview]
  EV --> PE[post_evaluation<br/>idempotent: Evaluation.post_processed]
  PE --> LP[learning plan]
  PE --> SK[SkillState: Kalman mastery<br/>+ ReviewItem SM-2]
  PE --> ST[Story Bank: trích STAR]
  PE --> OS[Onsite: cập nhật vòng / báo cáo]
  SK --> DR[Drill 10 phút/ngày<br/>review đến hạn + câu mới cho năng lực yếu nhất]
  LP --> QZ[Quiz xác nhận nhiệm vụ ≥70%] & TU[Gia sư Q&A theo nhiệm vụ]
  ST --> CV[CV Doctor<br/>grounded ≥80% token overlap]
  IV --> RT[Retake 1 câu → before/after]
  IV --> MR[Mentor review<br/>AI chọn khoảnh khắc yếu]
```

| # | Tính năng | API chính | Ghi chú thiết kế |
|---|---|---|---|
| 1 | **Retake 1 câu** | `POST /interviews/{id}/questions/{qid}/retake`, `GET …/retakes` | Chấm lại bằng cùng rubric (`evaluation/scoring.py`) → `delta`, `resolved` (các điểm cần cải thiện đã khắc phục); cập nhật mastery |
| 2 | **Mastery + spaced repetition + drill** | `GET /skills?today=`, `POST /drills/today {day}`, `POST /drills/{id}/items/{i}/answer` | Mastery = Kalman 1 chiều (nhiễu quan sát 1.0, nhiễu quá trình 0.05, trọng số theo độ khó) → hiển thị `mastery ± uncertainty`; câu ≤2 điểm vào hàng ôn **SM-2**; drill theo **ngày địa phương của user**; streak; nhắc hằng ngày bằng LocalNotifications (app) |
| 3 | **Roadmap tutor** | `POST /interviews/{id}/plan/tasks/{w:i}/quiz`, `POST /quizzes/{id}/submit`, `POST /tutor/ask` | Nhiệm vụ chỉ "xong" khi qua quiz (≥70%, lưu `learning_plans.progress`); đáp án/rubric **không bao giờ gửi xuống client** trước khi nộp; gia sư bị giới hạn trong chủ đề nhiệm vụ và không làm hộ quiz |
| 4 | **STAR Story Bank** | `/stories` CRUD, `POST /stories/suggest` | Tự trích từ câu trả lời hành vi; hiển thị phần STAR còn thiếu; gợi ý chuyện hợp với câu hỏi mới (fit 1–5 + cách kể) |
| 5 | **Mock Onsite nhiều vòng** | `POST /onsite`, `POST /onsite/{id}/rounds/{n}/start` | LLM dựng blueprint (HR → Tech → Hiring manager…) từ JD, mỗi vòng 1 chuyên gia + style; vòng phải làm tuần tự (409 nếu nhảy cóc); báo cáo tổng + quyết định |
| 6 | **Panel interview** | `POST /interviews {panel:[…]}` (≤2 người thêm) | Engine chọn người hỏi theo trọng số chuyên môn với năng lực của câu, xoay vòng khi hoà; follow-up thứ 2 do người kia hỏi; agent gửi data `{"type":"speaker"}` để UI đổi tên/avatar |
| 7 | **Live coding / whiteboard** | `POST /interviews/{id}/code` | Test chạy **trong trình duyệt** (Web Worker dùng-một-lần, gỡ fetch/XHR/WebSocket/importScripts, timeout 3 s → terminate); server lưu bài, LLM review (vision cho whiteboard), nộp bài = lượt trả lời → interviewer hỏi tiếp về chính code đó. Video mode: client gửi `{"type":"speak"}` để agent đọc lượt mới. PNG whiteboard được decode + re-encode (bỏ metadata, giới hạn 2 MB/8 MP) |
| 8 | **Phân tích phong thái on-device** | `POST /interviews/{id}/delivery` | **Opt-in**; MediaPipe FaceLandmarker (4 fps) + WebAudio (RMS, pitch autocorrelation) chạy trên máy; chỉ gửi số tổng hợp (nhìn camera %, mặt trong khung, cử động đầu, ngắt nghỉ >3 s, biến thiên ngữ điệu). **Không suy đoán cảm xúc/tính cách**. Chế độ avatar/audio → server bỏ chỉ số hình ảnh |
| 9 | **Comtor Interpretation Lab** | `/interpretation/glossaries`, `/sessions`, `…/attempts`, `/stats` | Glossary từ JD (+ seed JA→VI); đoạn hội thoại họp dự án; nghe (TTS) → dịch (STT) → chấm ý (bỏ sót/thêm/sai), thuật ngữ (đối chiếu glossary), kính ngữ, **độ trễ** (hết audio nguồn → tiếng đầu tiên: ≤1.5 s nhanh, ≤3 s ổn) |
| 10 | **CV Doctor** | `POST /cv-doctor` | Gợi ý phải trích **nguyên văn bằng chứng** từ CV hoặc câu trả lời phỏng vấn; server kiểm tra token overlap ≥80% và **loại gợi ý bịa** (`dropped_ungrounded` hiển thị cho user) |
| 11 | **Self-intro coach** | `POST /self-intro`, `…/attempts` | Kịch bản theo JD, độ dài (30–180 s), mức trang trọng (keigo); chấm độ bao phủ ý chính, tốc độ, từ đệm, độ dài so với mục tiêu |
| B2B | **Tổ chức + mentor review** | `/orgs`, `/orgs/join`, `/orgs/{id}/dashboard`, `/interviews/{id}/mentor-reviews`, `/mentor-reviews/{id}/claim|comments|complete` | Vai trò admin/mentor/learner; admin/mentor chỉ thấy **số liệu tổng hợp**; transcript chỉ mở cho mentor khi **học viên chủ động nhờ review**; AI chọn sẵn các khoảnh khắc điểm thấp |

**Frontend**: `@iq/core/screens/ai/*` (PracticeHub, Drill, StoryBank, Onsite, InterpretationLab, CvDoctor, SelfIntro, Org, MentorReview) dùng chung cho web (route riêng + mục "Công cụ AI" ở sidebar) và mobile (tab **Luyện mỗi ngày** + `ToolPage` chung bọc từng màn hình). Tích hợp vào màn sẵn có: Results (retake, thẻ phong thái, nhờ mentor), LearningPlanView (quiz + gia sư), Interview (panel, code panel, consent phân tích phong thái), PrepWizard (chọn hội đồng). `Platform` adapter có thêm `stt` (Web Speech API / native SpeechRecognition) và `scheduleDailyReminder` (LocalNotifications).

**Cố ý KHÔNG làm**: copilot gợi ý câu trả lời trong buổi phỏng vấn thật (gian lận, rủi ro pháp lý/uy tín); suy đoán cảm xúc/tính cách từ khuôn mặt.

### 3.10 Quy trình phát triển có AI & triển khai (v0.7)

Chi tiết: [`docs/sdlc/README.md`](docs/sdlc/README.md) (quy trình) và [`infra/README.md`](infra/README.md) (hạ tầng, CI/CD).

| Lớp | Thành phần | Vai trò |
|---|---|---|
| Hướng dẫn chung | `CLAUDE.md` | Quy ước code, lệnh, điều cấm — Claude Code đọc ở mọi phiên (local và GitHub) |
| Agent | `.claude/agents/` (9 agent) | requirements-analyst, solution-architect, code-designer (opus) · backend/frontend-implementer, test-designer, qa-runner, release-manager (sonnet) · code-reviewer (opus, chỉ đọc) |
| Lệnh | `.claude/skills/sdlc*` | `/sdlc` (điều phối, chạy đúng 1 pha rồi dừng), `/sdlc-requirements`, `-design`, `-code-design`, `-implement`, `-test`, `-review`, `-release`, `-status` |
| Cổng | `tools/sdlc/sdlc.py gate/approve` | Pha sau chỉ chạy khi pha trước được **người** duyệt (front matter `status: approved`) |
| Rào chắn | `.claude/settings.json` + hooks | Cấm AI tự duyệt, push, merge, deploy, `terraform apply`, `aws`, đọc secret; chặn sửa migration đã commit; tự format/lint; không kết thúc lượt khi backend đỏ |
| Truy vết | `sdlc.py trace` + marker `FEAT-xxx:AC-n` | AC → TC → test tự động; CI fail nếu test plan đã duyệt mà còn AC chưa có test |
| CI | `ci.yml` | lint, 81 test, migration up/down/up trên Postgres 16, typecheck, build, 5 bộ E2E, SDLC trace |
| Review AI | `claude-review.yml`, `claude.yml` | Review PR theo thiết kế + checklist bảo mật; `@claude` trên issue/PR |
| CD | `deploy.yml` → `deploy-env.yml` | OIDC → ECR (tag SHA, immutable) → staging (migration task → 3 service ECS → web S3/CloudFront → smoke) → **production sau khi người duyệt environment** |
| Hạ tầng | `infra/terraform` | ECS Fargate (api/worker/agent), RDS Postgres 16, ElastiCache Redis (TLS), S3 KMS, CloudFront, ALB, Secrets Manager, autoscaling, alarm; LiveKit Cloud |
| Mobile | `mobile.yml` + Fastlane | Play internal / TestFlight, chạy tay, environment `mobile-release` |

Bảo mật cấu hình: khi `ENV=staging|prod`, app từ chối khởi động nếu `JWT_SECRET` yếu và tắt `AUTO_CREATE_SCHEMA`; `DATABASE_URL` được ghép từ `DB_HOST` + mật khẩu do RDS quản lý (không lưu DSN đầy đủ ở đâu).

### 3.11 FEAT-001 — Mô phỏng SDLC

Ứng viên đi trọn một case: hỏi stakeholder AI để làm rõ yêu cầu (≤ 15 câu) → viết yêu cầu + AC → thiết kế → thiết kế code → lập trình (JS, test chạy trong trình duyệt) → test case → kế hoạch triển khai → báo cáo mức sẵn sàng theo level. Pha theo vai trò (dev 6 pha, QA 3, BA 3). Điểm mỗi pha = ½ LLM + ½ chỉ số khách quan (tỉ lệ sự thật khai thác được / độ phủ checklist / tỉ lệ test đạt). Dữ liệu ẩn của kịch bản chỉ được serialize qua `session_out()` và chỉ mở phần bị bỏ sót sau khi nộp pha, toàn bộ sau khi hoàn thành. Toàn bộ tài liệu pha: `docs/features/FEAT-001-sdlc-simulation/`.

## 4. Domain Packs — mở rộng ngành nghề

```python
DomainPack(
  key="sales", name="B2B Sales", version="sales-2027.01",
  competencies=(Competency("prospecting", ...), Competency("negotiation", ...), ...),
  question_types=(QuestionType("role_play", ...), QuestionType("behavioral", ...)),
  interviewer_persona="You are a sales director...",
  question_guidelines="...", rubric=DEFAULT_RUBRIC,
  question_mix={"role_play": 0.4, "behavioral": 0.3, "case": 0.3},
)
register(SALES_PACK)
```

Không phải sửa module nào khác: sinh câu hỏi, engine, chấm điểm, gap analysis đều đọc từ pack. Khi số ngành lớn (> 10) hoặc cần cho admin tự chỉnh: chuyển pack từ code sang bảng `domain_packs` (JSONB) + admin UI, giữ nguyên interface `get_domain()`.

---

## 5. Data model

```mermaid
erDiagram
  users ||--o{ documents : uploads
  users ||--o{ question_sets : owns
  documents ||--o{ question_sets : "cv_id / jd_id"
  question_sets ||--|{ questions : contains
  question_sets ||--o{ interviews : "practised in"
  interviews ||--|{ interview_turns : "append-only transcript"
  interviews ||--o| evaluations : "1:1"
  interviews ||--o| learning_plans : "1:1"
  learning_resources }o--o{ learning_plans : "referenced by id"
  users ||--o{ skill_states : "mastery/competency"
  users ||--o{ review_items : "SM-2 queue"
  users ||--o{ drills : "1/ngày"
  learning_plans ||--o{ task_checks : "quiz"
  users ||--o{ stories : STAR
  onsite_loops ||--o{ interviews : "rounds"
  interviews ||--o{ question_retakes : retake
  interviews ||--o{ code_submissions : "live coding"
  users ||--o{ glossaries : comtor
  users ||--o{ interpretation_sessions : comtor
  users ||--o{ cv_reviews : "CV doctor"
  users ||--o{ self_intros : intro
  organizations ||--o{ org_members : members
  organizations ||--o{ mentor_reviews : queue
  users ||--o{ sdlc_sessions : "FEAT-001"
```

| Bảng | Ghi chú scale |
|---|---|
| `documents` | File ở S3 (key `users/{uid}/documents/{id}.{ext}`), DB chỉ giữ text + profile JSONB |
| `appearance_presets`, `background_images` | Migration `0003`; `interviews` thêm snapshot ngoại hình (JSONB) |
| `question_sets`, `questions` | `persona`, `style` (migration `0002`). Câu hỏi là dòng riêng → có thể thống kê độ khó/điểm trung bình theo câu, tái sử dụng |
| `interviews` | Index `(user_id, created_at)` cho Dashboard; `overall_score` denormalize để list không cần join |
| `interview_turns` | Bảng lớn nhất. Append-only, unique `(interview_id, seq)` (idempotent). Khi lớn: partition theo tháng `created_at` |
| `evaluations`, `learning_plans` | 1:1 với interview, JSONB (Postgres) |
| `learning_resources` | Catalog kiểm duyệt; phase 2 thêm `embedding vector(…)` |
| v0.7 (migration `0005`) | `sdlc_sessions`: kịch bản (công khai + ẩn), pha, hội thoại, sự thật đã khai thác, báo cáo — JSON trong 1 dòng/phiên; index `user_id`, `created_at` |
| v0.6 (migration `0004`) | `skill_states` unique `(user, domain, competency)`; `review_items` index `user_id`, `due_at` + unique nguồn câu hỏi (không trùng thẻ ôn); `drills` unique `(user, day)`; `task_checks`, `stories`, `onsite_loops`, `question_retakes`, `code_submissions` (whiteboard ở S3), `glossaries`, `interpretation_sessions`, `cv_reviews`, `self_intros`, `organizations`, `org_members`, `mentor_reviews`. `interviews` thêm `panel`, `onsite_id/onsite_round`, `delivery_metrics`; `interview_turns.speaker`; `learning_plans.progress`; `evaluations.post_processed` |

Tất cả JSON dùng `JSON` trên SQLite (dev/test) và **JSONB trên Postgres** (`JSONType` variant). Schema do **Alembic** quản lý (`alembic/versions/0001_initial_schema.py`); `AUTO_CREATE_SCHEMA` chỉ dùng cho dev.

---

## 6. Chiến lược scale

| Thành phần | Nút thắt | Chiến lược |
|---|---|---|
| API | CPU, connection DB | Stateless → HPA theo CPU/RPS. Pool DB 10 + overflow 20/pod; đặt **PgBouncer** khi > ~20 pod |
| Job workers | LLM latency, rate limit provider | `max_jobs=20`/worker (I/O-bound), scale theo độ dài queue (KEDA). Tách queue `evaluation` riêng khi cần ưu tiên. Job idempotent + `_job_id` chống enqueue trùng, `max_tries=3` |
| Realtime agents | CPU (VAD, audio), số phòng | Mỗi process nhiều phòng; LiveKit tự phân phòng cho các worker sẵn sàng. HPA theo số job active. Graceful drain khi scale down (để buổi phỏng vấn đang chạy kết thúc) |
| LiveKit SFU | Băng thông, UDP | LiveKit Cloud hoặc cluster tự host đa region (gần người dùng VN: Singapore/Tokyo) |
| PostgreSQL | Ghi transcript | Ghi từng lượt (nhỏ), index hợp lý, read replica cho Dashboard/analytics, partition `interview_turns` |
| Redis | Bộ nhớ state | State mỗi phỏng vấn vài KB, TTL 6h. Redis managed + replica |
| LLM | Chi phí, rate limit | Model routing (fast cho extract/live turn, smart cho sinh câu hỏi/chấm), prompt cố định ngắn, template thay cho LLM ở phần cố định, theo dõi `tokens_used` mỗi interview, quota theo user/gói |
| S3 | — | Presigned URL, lifecycle xoá recording/CV sau N ngày |

**Ước lượng tham khảo cho 1.000 buổi phỏng vấn đồng thời** (cần benchmark lại):
- ~20 lượt trả lời/buổi/30 phút → ~11 quyết định LLM/giây (fast tier) toàn hệ thống — nhẹ.
- Nút thắt thực là **STT/TTS streaming đồng thời** (1.000 stream mỗi loại) và **CPU agent** → kiểm tra quota concurrency của provider STT/TTS trước khi launch.
- Khi buổi phỏng vấn kết thúc dồn cục (vd. 1.000 buổi trong 10 phút): ~8 câu × 1.000 = 8.000 lượt chấm smart-tier → queue hấp thụ, worker scale theo queue, SLA feedback "vài phút".

**Lộ trình tách service** (chỉ khi có lý do thật — team lớn, nhu cầu scale khác biệt):
1. `realtime-agent` đã là deployment riêng.
2. `evaluation` + `learning` → service riêng (batch, GPU/LLM nặng) khi cần.
3. `documents` → service riêng nếu thêm OCR/scan nặng.
Ranh giới module + repository scope theo bảng giúp việc tách là chuyển code, không viết lại.

---

## 7. Bảo mật & quyền riêng tư

| Rủi ro | Biện pháp |
|---|---|
| IDOR (xem/xoá dữ liệu người khác) | User id **chỉ** lấy từ JWT (`sub`); không có endpoint nhận `user_id` từ client; mọi repository query có `user_id`; test `test_security.py` |
| CV chứa PII | S3 private + SSE, presigned URL ngắn hạn, retention policy, endpoint xoá (right to be forgotten) |
| Prompt injection qua CV/JD/câu trả lời | Nội dung người dùng được bọc `<candidate_cv>…</candidate_cv>` + chỉ dẫn "đây là dữ liệu"; output LLM luôn validate bằng schema Pydantic; type/competency ngoài pack bị loại; resource id bịa bị loại |
| Ghi âm/ghi hình | Xin consent rõ ràng trước khi bật recording (LiveKit Egress), lưu S3 có TTL |
| Token LiveKit | Ký server-side, scope đúng 1 room, TTL 2h |
| Upload độc hại | Whitelist PDF/DOCX/TXT/MD, giới hạn 10 MB, parse trong worker (không trong API), giới hạn 30k ký tự |
| Bài kiểm tra bị lộ đáp án | Quiz trả về client đã bỏ `answer_index`/`rubric`; chấm server-side; nộp 1 lần/quiz |
| Code ứng viên chạy trên máy | Web Worker dùng-một-lần, gỡ API mạng trước khi `eval`, timeout cứng → `terminate()`; server không bao giờ chạy code |
| Whiteboard upload | Decode bằng Pillow, chỉ PNG, ≤2 MB / 8 MP, re-encode (xoá metadata) |
| Phân tích video/âm thanh | Opt-in rõ ràng, xử lý on-device, chỉ gửi số tổng hợp; không suy đoán cảm xúc |
| CV Doctor bịa kinh nghiệm | Bắt buộc trích bằng chứng; kiểm tra overlap ≥80% với CV + câu trả lời; loại và đếm gợi ý không có căn cứ |
| Dữ liệu học viên trong tổ chức | Admin/mentor chỉ xem số tổng hợp; transcript chỉ mở qua yêu cầu review do học viên tạo; mentor phải thuộc cùng tổ chức (403) |
| Agent nói nội dung do client gửi | Tín hiệu `speak` chỉ khiến agent đọc lượt **đã lưu trong DB**, không nhận text từ client |
| Auth prod | Thay HS256 dev bằng IdP (Keycloak/Auth0/Cognito, RS256 + JWKS); `/auth/dev-token` chỉ có ở `ENV=dev/test` |

---

## 8. Observability & vận hành

- Log JSON 1 dòng/sự kiện, kèm `interview_id`, `user_id`, `job` (`app/core/logging.py`) → Loki/ELK.
- `/healthz` (liveness), `/readyz` (kiểm tra DB) cho K8s probes.
- Metric cần thêm (OpenTelemetry): latency từng chặng realtime (STT/LLM/TTS), độ dài queue, tỉ lệ job fail, token/interview, tỉ lệ follow-up, phân bố điểm theo `rubric_version`.
- Sweeper định kỳ: re-enqueue entity kẹt ở `pending/parsing/evaluating` quá X phút (bù cho trường hợp commit xong nhưng enqueue lỗi).

---

## 9. Review scaffold persistence cũ & thay đổi

| Vấn đề trong scaffold | Ảnh hưởng | Đã sửa |
|---|---|---|
| `GET /interviews?user_id=…` nhận user id từ query | Ai cũng xem được lịch sử người khác | Lấy từ JWT, bỏ tham số |
| `GET/DELETE /interviews/{id}` không kiểm tra chủ sở hữu | IDOR: xoá/xem được buổi của người khác | Query luôn kèm `user_id`, trả 404 |
| `session_store` in-memory | Không scale ngang, restart pod mất phỏng vấn đang chạy | Redis `StateStore` + lock + rehydrate từ transcript |
| Chỉ lưu khi `workflow.is_complete()` | Pod chết giữa buổi → mất toàn bộ transcript | Ghi từng lượt vào `interview_turns`, commit mỗi lượt |
| Transcript là 1 cột JSON lớn | Row phình, không query/phân tích theo lượt được | Bảng `interview_turns` riêng |
| Repository tự `commit()` | Không gộp nhiều thao tác vào 1 transaction | Repository chỉ `flush()`; unit of work ở request/job |
| `datetime.utcnow` (naive, deprecated) | Sai múi giờ khi so sánh, cảnh báo trên Python 3.12+ | `DateTime(timezone=True)` + `datetime.now(UTC)` |
| `scores/feedback/plan` để TODO | Không có feedback & lộ trình | Module `evaluation` + `learning` đầy đủ, chạy tự động |
| `init_db()` lúc startup cả prod | Đua migration giữa các pod | Alembic `migrate` job riêng; `AUTO_CREATE_SCHEMA` chỉ cho dev |
| Offset pagination | Chậm & lệch trang khi dữ liệu lớn | Keyset pagination (`?before=<id>`) |

**Migration dữ liệu cũ** (nếu đã có bảng `interviews` theo scaffold): đổi tên thành `interviews_legacy`, chạy `alembic upgrade head`, rồi script one-off tách `transcript` JSON thành các dòng `interview_turns` (seq theo thứ tự mảng) và `scores/feedback/plan` sang `evaluations`/`learning_plans`.

---

## 10. Cấu trúc code

```
interview-platform/
├── ARCHITECTURE.md            ← tài liệu này
├── CLAUDE.md                  ← hướng dẫn cho Claude Code
├── .claude/                   ← agents, skills (/sdlc…), hooks, settings (rào chắn)
├── .github/workflows/         ← ci, claude-review, claude, deploy (+ deploy-env), mobile
├── docs/sdlc/                 ← quy trình + template 6 pha
├── docs/features/FEAT-*/      ← tài liệu từng tính năng (requirements → release)
├── tools/sdlc/sdlc.py         ← new · status · gate · approve (người) · trace
├── infra/terraform/           ← AWS: shared (ECR, OIDC) · staging · production
├── docker-compose.yml         ← Postgres(pgvector) · Redis · MinIO · LiveKit · api · worker×2 · agent
├── backend/
│   ├── app/
│   │   ├── main.py            ← app factory, routers, health, /meta/*, /auth/dev-token (dev)
│   │   ├── core/              ← config (pydantic-settings), security (JWT), errors, logging
│   │   ├── db/                ← engine/session/UoW, tất cả ORM models
│   │   ├── domains/           ← DomainPack: it.py, comtor.py, registry.py
│   │   ├── i18n/              ← languages.py (vi, en, ja, zh, ko)
│   │   ├── interviewers/      ← personas.py (11 chuyên gia), styles.py (7 style)
│   │   ├── appearance/        ← schemas (enum), defaults theo chuyên gia, presets, ảnh nền, router
│   │   ├── llm/               ← LLMClient port, anthropic_client, fake (offline), factory
│   │   ├── infra/             ← storage (local/S3), queue (inline/arq), state_store (memory/Redis)
│   │   ├── modules/
│   │   │   ├── documents/     ← upload, extract text, detect language, profile extraction
│   │   │   ├── question_bank/ ← match analysis + sinh câu hỏi theo pack/level/ngôn ngữ
│   │   │   ├── interviews/    ← engine, templates, service, router (REST + SSE)
│   │   │   │   └── realtime/  ← LiveKit agent + chọn STT/TTS theo ngôn ngữ
│   │   │   ├── evaluation/    ← chấm điểm song song (scoring.py dùng chung), metrics giao tiếp, feedback
│   │   │   ├── learning/      ← gap analysis, roadmaps.py (roadmap.sh), kế hoạch tuần, catalog seed
│   │   │   ├── practice/      ← retake, mastery (Kalman), SM-2, drill hằng ngày
│   │   │   ├── tutor/         ← quiz xác nhận nhiệm vụ, gia sư Q&A
│   │   │   ├── stories/       ← STAR story bank + gợi ý
│   │   │   ├── onsite/        ← blueprint nhiều vòng, báo cáo tổng
│   │   │   ├── coding/        ← nộp code/whiteboard, LLM review
│   │   │   ├── delivery/      ← nhận số liệu phong thái (consent) + tip
│   │   │   ├── interpretation/← Comtor lab: glossary, đoạn dịch, chấm, thống kê
│   │   │   ├── cvdoctor/      ← gợi ý CV có kiểm tra bằng chứng
│   │   │   ├── selfintro/     ← kịch bản + chấm tự giới thiệu
│   │   │   ├── orgs/          ← tổ chức, vai trò, dashboard, mentor review
│   │   │   └── sdlc/          ← FEAT-001 mô phỏng SDLC
│   │   └── workers/           ← tasks.py (5 job idempotent, gồm post_evaluation), main.py (arq)
│   ├── alembic/               ← migrations (async env, URL từ DATABASE_URL)
│   └── tests/                 ← e2e, comtor, rehydrate, bảo mật, persona/style, roadmap, appearance practice, simulation, coaching, sdlc (81 tests)
└── frontend/                  ← npm workspaces
    ├── packages/core/         ← @iq/core: api (+features.ts), stores, avatar, video, delivery/, coding/, i18n, components, screens (+ai/)
    ├── apps/web/              ← Vue SPA (vue-router, sidebar)
    └── apps/mobile/           ← Ionic Vue + Capacitor (android/, ios/ đã cấu hình quyền)
```

---

## 11. Roadmap

| Phase | Nội dung | Ghi chú |
|---|---|---|
| **P1 — MVP (codebase hiện tại)** | IT + Comtor; 5 ngôn ngữ; text/voice/video; feedback; lộ trình | Chạy được offline với FakeLLM; cắm LLM thật bằng env |
| **P1.5 — Production hardening** | IdP thật, sweeper job, OpenTelemetry, rate limit/quota theo gói, recording + consent, cache TTS câu hỏi | |
| **P1.6 — AI features (v0.6, đã có)** | Retake, mastery/SM-2/drill, gia sư + quiz, story bank, onsite, panel, live coding, phong thái on-device, Comtor lab, CV Doctor, tự giới thiệu, tổ chức + mentor | |
| **P1.7 — Quy trình AI + CI/CD (v0.7, đã có)** | Agents/cổng duyệt/truy vết, GitHub Actions, Terraform AWS, Fastlane; FEAT-001 Mô phỏng SDLC | Terraform/Fastlane chưa chạy trên tài khoản thật |
| **P2 — Chất lượng** | Calibration rubric (so điểm AI với mentor review — dữ liệu đã có từ v0.6), chạy code nhiều ngôn ngữ (sandbox server-side), STT đa ngôn ngữ cho comtor, RAG catalog bằng pgvector | |
| **P3 — Mở rộng** | Domain pack mới (Sales, Marketing, Kế toán, Điều dưỡng…), admin UI cho pack/catalog, B2B (công ty/trường dùng để sàng lọc), analytics tiến bộ theo thời gian | |

---

## 12. Việc cần xác minh trước khi lên production

1. **LiveKit Agents API** (`realtime/agent.py`): viết theo livekit-agents 1.x (`Agent.llm_node`, `AgentSession`, `WorkerOptions`) — pin version và kiểm tra lại tên hàm/tham số.
2. **STT/TTS theo ngôn ngữ** (`realtime/speech.py`): xác nhận provider đã chọn hỗ trợ đủ `vi-VN, ja-JP, zh-CN, ko-KR, en-US`, chất lượng với giọng Việt chêm tiếng Anh, và quota stream đồng thời; điền `tts_voices`.
3. **Tên model LLM** trong `LLM_MODEL_FAST/SMART`: đặt theo tài khoản provider của bạn.
4. **Latency budget** mục 3.2 là mục tiêu thiết kế — benchmark end-to-end với provider thật.
5. **Catalog tài liệu** (`learning/seed.py`) là dữ liệu mẫu — cần đội nội dung bổ sung/kiểm duyệt.
6. **roadmap.sh**: chỉ dùng link (theo license). Định kỳ kiểm tra slug/Projects/Questions còn đúng; muốn nhúng nội dung hoặc sync tiến độ phải xin phép tác giả.
7. **Voice theo chuyên gia**: điền `Language.tts_voices` theo dạng `"<provider>:<male|female>"`; truyền `tts_rate` của style vào option tốc độ của plugin TTS nếu version bạn dùng hỗ trợ.
8. **Avatar chuyên gia**: đã có avatar minh hoạ render từ `GET /interviews/{id}/appearance`; trường `avatar` trong `/meta/interviewers` có thể bỏ hoặc trỏ tới ảnh render sẵn của ngoại hình mặc định.
9. **Background processor**: `@livekit/track-processors` tải MediaPipe model/WASM từ CDN mặc định — nên self-host (`assetPaths`) cho prod; trình duyệt không hỗ trợ (`supportsBackgroundProcessors()`=false) sẽ bỏ qua phông nền, vẫn gửi video.
10. **Touch-up** dùng CSS canvas filter (xấp xỉ) — đủ cho ánh sáng/màu; không có làm mịn da/biến đổi khuôn mặt (cố ý).
11. **MediaPipe (phân tích phong thái)**: WASM + model `face_landmarker.task` mặc định tải từ CDN — self-host qua `VITE_MEDIAPIPE_WASM`, `VITE_FACE_MODEL`. Ngưỡng nhìn camera (|yaw|<15°, |pitch|<12°) và ngắt nghỉ (RMS 0.015, >3 s) cần hiệu chỉnh với dữ liệu thật.
12. **STT cho practice tools**: Web Speech API không có trên Firefox và trong WebView → app dùng `@capacitor-community/speech-recognition` (iOS cần `NSSpeechRecognitionUsageDescription`, Android 11+ cần `<queries>` RecognitionService — đã thêm). Chất lượng nhận dạng tiếng Nhật/Việt khác nhau theo máy; luôn cho phép gõ thay thế.
13. **Live coding** hiện chỉ chạy test JavaScript trong trình duyệt; ngôn ngữ khác cần sandbox server-side (Firecracker/gVisor, không mạng, giới hạn CPU/RAM).
14. **Nhắc hằng ngày** chỉ có trên app (LocalNotifications); web cần Web Push + service worker nếu muốn.
15. **Hạ tầng**: `infra/terraform` mới được kiểm cú pháp (python-hcl2) — chạy `terraform init && terraform validate && terraform plan` ở staging trước; tên model trong `LLM_MODEL_FAST/SMART` và cỡ instance là giá trị đề xuất.
16. **Workflow GitHub** đã qua `actionlint` nhưng chưa chạy trên GitHub; cần tạo environments `build`/`staging`/`production`/`mobile-release` với required reviewers và secret `ANTHROPIC_API_KEY`.
17. **Claude Code**: định dạng agent/skill/hook theo tài liệu hiện hành (code.claude.com/docs) — kiểm tra lại khi nâng phiên bản Claude Code; hook cần `jq`, `ruff`, `pytest` trong PATH.
