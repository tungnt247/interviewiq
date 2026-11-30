# InterviewIQ — Frontend (Web + Mobile app)

Monorepo (npm workspaces). **One codebase for the screens, two shells:**

```
frontend/
├── packages/core/        @iq/core — dùng chung 100% logic + màn hình (responsive)
│   └── src/
│       ├── api/client.ts         typed API client, SSE, pollUntil, configureApi()
│       ├── api/features.ts       API cho bộ tính năng AI (v0.6)
│       ├── platform.ts           adapter: storage · haptics · keep-awake · open link · effects · STT · nhắc hằng ngày
│       ├── nav.ts                điều hướng trừu tượng (web router / Ionic router tự cung cấp)
│       ├── i18n/                 vi / en (features.ts: chuỗi cho công cụ AI)
│       ├── delivery/analyzer.ts  phân tích phong thái on-device (MediaPipe + WebAudio, opt-in)
│       ├── coding/runner.ts      chạy test JS trong Web Worker cô lập
│       ├── stores/               session · prep (wizard) · history · appearance (Pinia)
│       ├── avatar/ video/        avatar SVG, pipeline video ứng viên
│       ├── composables/          useInterviewRoom (LiveKit + data channel), useInterviewerAvatar, useSpeech
│       ├── components/           ScoreRing, CompetencyBars, Sparkline, FileDrop, AvatarImg,
│       │                         LearningPlanView, AppearanceEditor, InterviewerAvatar, MicButton, DocPicker,
│       │                         TaskQuiz, TutorChat, RetakeBox, DeliveryCard, MentorRequest, CodePanel, Whiteboard
│       ├── screens/              Login · Dashboard · PrepWizard · Interview (text/video)
│       │                         · Results · Plan · Appearance
│       │   └── ai/               PracticeHub · Drill · StoryBank · Onsite · InterpretationLab
│       │                         · CvDoctor · SelfIntro · Org · MentorReview · Sdlc
│       └── ui/theme.css          design tokens
├── apps/web/             @iq/web — Vue 3 SPA: sidebar layout, vue-router, code-split routes
└── apps/mobile/          @iq/mobile — Ionic Vue + Capacitor 7 → iOS & Android
    ├── src/pages/        IonPage bọc các screen dùng chung (tabs, header native, back); ToolPage chung cho công cụ AI
    ├── src/platform.ts   Capacitor: Preferences, Haptics, KeepAwake, Browser, SpeechRecognition, LocalNotifications
    ├── android/          project Android (CAMERA, RECORD_AUDIO, POST_NOTIFICATIONS, <queries> RecognitionService)
    └── ios/              project iOS (NSCamera/NSMicrophone/NSSpeechRecognitionUsageDescription, audio background)
```

## Chạy

```bash
cd frontend
npm install
# backend: cd ../backend && make dev   (http://localhost:8000, LLM giả lập)
npm run dev:web        # http://localhost:5173
npm run dev:mobile     # http://localhost:5174 (xem app mobile trên trình duyệt)
npm run typecheck      # vue-tsc cho core + web + mobile
npm run build          # build cả 2 app
```

### Build app điện thoại

```bash
cd frontend/apps/mobile
echo "VITE_API_URL=https://api.your-domain.vn" > .env   # điện thoại không gọi được localhost
npm run android        # build → cap sync → mở Android Studio
npm run ios            # build → cap sync → mở Xcode (cần macOS; chạy `pod install` trong ios/App lần đầu)
```

Backend phải cho phép CORS từ `capacitor://localhost` (iOS) và `https://localhost` (Android) — đã có trong `cors_origins` mặc định.

## Màn hình

| Màn hình | Web | Mobile |
|---|---|---|
| Đăng nhập | `/login` | `/login` |
| Tổng quan: thống kê, biểu đồ tiến bộ, lịch sử | `/` | tab **Trang chủ** (kéo để làm mới) |
| Tạo buổi luyện tập: CV/JD → thiết lập → chuyên gia → style → bộ câu hỏi | `/practice/new` | tab **Luyện tập** |
| Phỏng vấn: nhắn tin (SSE) / video-voice (LiveKit), đổi ngoại hình giữa cuộc gọi | `/interview/:id` (toàn màn hình) | push toàn màn hình, giữ màn hình sáng |
| Kết quả: điểm, năng lực, giao tiếp, từng câu, lộ trình roadmap.sh, bản ghi | `/results/:id` | push, nút back |
| Lộ trình: nhiệm vụ chỉ xong khi qua quiz, hỏi gia sư AI | `/plan` | tab **Lộ trình** |
| Ngoại hình | `/appearance` | **Tài khoản → Ngoại hình** |
| Luyện mỗi ngày: mastery ± độ bất định, streak, drill, nhắc hằng ngày, lưới công cụ | `/daily` · `/daily/drill` | tab **Luyện mỗi ngày** · `/drill` |
| Kho câu chuyện STAR | `/stories` | Tài khoản → Công cụ AI |
| Onsite nhiều vòng | `/onsite` · `/onsite/:id` | như trên |
| Phòng lab Comtor (luyện dịch, glossary flashcard, thống kê) | `/interpretation` | như trên |
| CV Doctor | `/cv-doctor` | như trên |
| Tự giới thiệu | `/self-intro` | như trên |
| Tổ chức & Mentor, mentor review | `/org` · `/mentor-reviews/:id` | như trên |
| Mô phỏng SDLC (FEAT-001) | `/sdlc` · `/sdlc/:id` | Tài khoản → Công cụ AI |

Tích hợp trong màn sẵn có: **Kết quả** (trả lời lại từng câu + before/after, thẻ phong thái, nhờ mentor), **Phỏng vấn** (tên/avatar người đang hỏi khi phỏng vấn hội đồng, trình soạn code + bảng trắng khi tới câu coding, consent phân tích phong thái ở màn pre-join), **Tạo buổi luyện tập** (chọn thêm tối đa 2 chuyên gia cho hội đồng).

## Khác biệt web ↔ app (qua `Platform`)

| | Web | iOS / Android |
|---|---|---|
| Lưu token, tiến độ | localStorage | Capacitor Preferences (prod: chuyển refresh token sang Keychain/Keystore) |
| Giữ màn hình sáng khi phỏng vấn | Screen Wake Lock API | `@capacitor-community/keep-awake` |
| Mở roadmap.sh | tab mới | in-app browser (SFSafariViewController / Custom Tabs) |
| Làm mờ / thay phông nền | bật | Android RAM ≥ 4 GB & ≥ 6 nhân; iOS tắt (WebGL segmentation nặng trong WebView) |
| Haptics | — | khi gửi câu trả lời, hoàn thành buổi, qua quiz |
| Nhận giọng nói (drill, Comtor lab, tự giới thiệu) | Web Speech API (Chrome/Edge/Safari; Firefox → gõ) | `@capacitor-community/speech-recognition` |
| Nhắc luyện hằng ngày | — (cần Web Push) | `@capacitor/local-notifications` |
| Phân tích phong thái | MediaPipe FaceLandmarker (GPU) + WebAudio | như web (WebView); tự tắt hình ảnh nếu dùng avatar/audio |

## Kiểm thử đã chạy

E2E bằng Chrome headless với backend thật (LLM giả lập), **cả 2 hành trình pass, 0 lỗi console**:
- Web 1440×900: đăng nhập → upload CV+JD (parse) → wizard 5 bước → phỏng vấn nhắn tin tới khi kết thúc (có follow-up) → kết quả + lộ trình → tick task (tiến độ được lưu) → dashboard → lộ trình → ngoại hình → pre-join video → đổi sang tiếng Anh.
- Mobile 390×844 (iOS UA, touch): cùng hành trình qua tab bar, trang push, nút back, tài khoản → ngoại hình, pre-join video.

- v0.6 (`features.mjs`, web): drill hằng ngày → kho STAR (thêm chuyện thiếu R, gợi ý chuyện cho câu hỏi) → tạo onsite 3 vòng → bắt đầu vòng 1 → Comtor lab (tạo bài, dịch, chấm; glossary từ JD + flashcard; thống kê) → CV Doctor (1 gợi ý bịa bị loại) → tự giới thiệu → tổ chức: admin tạo, mentor (user thứ 2) tham gia bằng mã, học viên nhờ review, mentor nhận/nhận xét/hoàn tất → phỏng vấn hội đồng + live coding (3/3 test, vòng lặp vô hạn bị huỷ sau timeout, nộp → interviewer hỏi tiếp) → thẻ phong thái. Kèm: quiz nhiệm vụ lộ trình (0% → 33% sau reload), gia sư, retake. **0 lỗi console.**
- v0.6 mobile (`mobile-ai.mjs`): tab Luyện mỗi ngày → drill → Comtor lab / Onsite / Tổ chức qua Tài khoản → back.

Chưa kiểm thử: cuộc gọi video thật (cần LiveKit server + agent) — gồm phân tích phong thái và tín hiệu `speak`/`speaker` qua data channel; nhận giọng nói thật (headless không có mic); thông báo native; build native bằng Xcode/Android Studio trên thiết bị thật.
