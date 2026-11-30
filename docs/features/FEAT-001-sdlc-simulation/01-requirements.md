---
feature: FEAT-001
title: Mô phỏng quy trình SDLC (SDLC Simulation)
phase: requirements
status: in-review
owner: requirements-analyst
approved_by:
approved_at:
---

# FEAT-001 — Mô phỏng quy trình SDLC: Requirements

## 1. Bối cảnh & mục tiêu
Phỏng vấn IT ngày càng hay dùng **case study nhiều bước** (làm rõ yêu cầu → thiết kế → code → test → triển khai) thay vì hỏi đáp rời rạc. InterviewIQ hiện luyện từng mảnh (system design, live coding) nhưng chưa luyện **cả chuỗi** và kỹ năng hỏi để làm rõ yêu cầu — kỹ năng mà nhà tuyển dụng đánh giá cao ở BA/QA/dev senior.

Mục tiêu: ứng viên đi trọn một case từ đề bài mơ hồ tới kế hoạch triển khai, được chấm từng pha và nhận báo cáo tổng.
**Chỉ số thành công** (sau 4 tuần): ≥ 30% người dùng IT thử ít nhất 1 phiên; ≥ 50% phiên bắt đầu được hoàn thành; điểm pha requirements trung bình tăng ≥ 0.5 giữa phiên 1 và phiên 3 của cùng người.

## 2. Người dùng & phạm vi
| Persona | Nhu cầu chính |
|---|---|
| Dev backend/frontend/fullstack | Luyện case end-to-end, đặc biệt hỏi làm rõ yêu cầu và trade-off thiết kế |
| QA / tester | Luyện phân tích yêu cầu → thiết kế test case → kế hoạch phát hành |
| BA | Luyện khai thác yêu cầu từ stakeholder, viết AC, thiết kế mức cao |

**Ngoài phạm vi:** ngành Comtor và ngành ngoài IT; chạy code ngôn ngữ khác JavaScript; chế độ video/voice cho stakeholder (bản đầu chỉ chat); chấm theo nhóm/nhiều ứng viên; sửa lại bài pha đã nộp.

## 3. User stories & acceptance criteria

### US-1: Bắt đầu một phiên mô phỏng
- AC-1: Given người dùng đã đăng nhập, When tạo phiên với `role` ∈ {backend, frontend, fullstack, qa, ba}, `level` ∈ {junior, mid, senior}, `language` ∈ ngôn ngữ hỗ trợ (tuỳ chọn `jd_id` của chính họ), Then nhận 201 với đề bài công khai (tiêu đề, bối cảnh, vai stakeholder) và danh sách pha theo vai trò: dev = requirements, design, code_design, implement, test_cases, deploy; qa = requirements, test_cases, deploy; ba = requirements, design, test_cases. Pha đầu `active`, các pha sau `locked`.
- AC-2: Given một phiên chưa hoàn thành, When gọi bất kỳ API nào của phiên (tạo, xem, danh sách, hỏi, nộp), Then phản hồi **không** chứa dữ liệu ẩn của kịch bản (danh sách sự thật của stakeholder, checklist test, rubric thiết kế/triển khai) ngoại trừ phần đã được mở theo AC-7/AC-9.
- AC-3: Given `role`/`level` không hợp lệ hoặc `jd_id` của người khác, When tạo phiên, Then 422 (giá trị) hoặc 404 (JD người khác).

### US-2: Làm rõ yêu cầu với stakeholder AI
- AC-4: Given pha `requirements` đang active, When người dùng gửi câu hỏi (1–1000 ký tự), Then stakeholder trả lời chỉ dựa trên sự thật của kịch bản, không liệt kê thông tin chưa được hỏi; câu hỏi và câu trả lời được lưu vào hội thoại của phiên.
- AC-5: Given đã dùng 15 câu hỏi trong phiên, When hỏi thêm, Then 409 và hội thoại không đổi.
- AC-6: Given pha `requirements` không còn active, When hỏi, Then 409.

### US-3: Nộp từng pha và nhận chấm điểm
- AC-7: Given pha `requirements` active, When nộp bản tóm tắt yêu cầu + AC (20–8000 ký tự), Then nhận điểm 1–5, điểm mạnh, thiếu sót; điểm kết hợp tỉ lệ sự thật đã khai thác được (tất định) và chất lượng bản viết (LLM); phản hồi **mở** danh sách sự thật quan trọng người dùng chưa khai thác.
- AC-8: Given pha `implement` active, When nộp code JavaScript kèm kết quả chạy test phía trình duyệt, Then điểm phản ánh tỉ lệ test đạt và nhận xét code; đề coding (tên hàm, code khởi đầu, test công khai) có trong đề bài từ đầu.
- AC-9: Given pha `test_cases` active, When nộp danh sách test case, Then điểm phản ánh độ phủ checklist ẩn (happy path, biên, lỗi, phi chức năng) và phản hồi mở các mục checklist bị bỏ sót.
- AC-10: Given một pha không phải pha active (đã nộp hoặc còn khoá), When nộp, Then 409; nội dung ngoài giới hạn độ dài → 422.
- AC-11: Given nộp xong một pha không phải pha cuối, Then pha đó `done` và pha kế tiếp chuyển `active`.

### US-4: Báo cáo tổng
- AC-12: Given nộp xong pha cuối, Then phiên `completed` với báo cáo: điểm tổng (trung bình các pha, 1 chữ số thập phân), điểm từng pha, nhận định so với `level` mục tiêu (đạt / gần đạt / chưa đạt), tối đa 3 bước tiếp theo; toàn bộ dữ liệu ẩn được mở để xem lại.

### US-5: Quyền riêng tư & lịch sử
- AC-13: Given phiên của người dùng khác, When xem/hỏi/nộp, Then 404.
- AC-14: When xem danh sách, Then chỉ thấy phiên của mình, mới nhất trước.

### US-6: Giao diện
- AC-15: Web và app mobile có màn tạo phiên, thanh tiến trình pha, khung chat stakeholder (có đếm câu hỏi còn lại), trình soạn cho từng pha (pha implement dùng trình soạn code + chạy test sẵn có), kết quả từng pha và báo cáo tổng; đủ chuỗi vi/en.

## 4. Yêu cầu phi chức năng
| Mã | Loại | Yêu cầu đo được |
|---|---|---|
| NFR-1 | Chi phí LLM | ≤ 1 lời gọi smart khi tạo + ≤ 15 lời gọi fast cho hỏi đáp + 1 smart mỗi pha + 1 smart báo cáo (≤ 23 lời gọi/phiên) |
| NFR-2 | Hiệu năng | Hỏi stakeholder p95 < 4 s; nộp pha p95 < 15 s (LLM thật) |
| NFR-3 | Bảo mật | User chỉ từ JWT; dữ liệu ẩn không rời server trước thời điểm mở (AC-2); nội dung người dùng gửi LLM được bọc như dữ liệu (chống prompt injection) |
| NFR-4 | i18n | Đề bài và phản hồi theo `language` phiên; UI vi + en |
| NFR-5 | Kiểm thử | Toàn bộ AC có test tự động chạy offline (FakeLLM) |

## 5. Ràng buộc & phụ thuộc
- Tái sử dụng: `LLMClient`, `coding/runner.ts` + `CodePanel` (chạy test JS trong Web Worker), `DocPicker`, khung `ToolPage` mobile.
- Cần migration mới (bảng phiên mô phỏng).

## 6. Câu hỏi mở (phải trả lời trước khi approve)
- [ ] Giới hạn 15 câu hỏi có phù hợp cho cả junior? (đề xuất: giữ 15, junior có gợi ý cách hỏi)
- [ ] Có cho làm lại pha (retake) như tính năng retake câu hỏi không? (bản này: không — mô phỏng phỏng vấn thật)
- [ ] Điểm mô phỏng có nên cập nhật mastery năng lực (practice/SkillState) không? (đề xuất: phiên sau)
- [ ] Gói miễn phí giới hạn bao nhiêu phiên/tháng? (phụ thuộc pricing)

## 7. Rủi ro
| Rủi ro | Ảnh hưởng | Giảm thiểu |
|---|---|---|
| Stakeholder AI "lỡ lời" tiết lộ sự thật chưa hỏi | Điểm requirements mất ý nghĩa | Prompt ràng buộc + chỉ đếm sự thật mà LLM báo đã mở **và** nằm trong danh sách; test với FakeLLM |
| Người dùng chèn lệnh vào câu hỏi để lấy toàn bộ sự thật | Lộ dữ liệu ẩn | Bọc dữ liệu người dùng, giới hạn độ dài, không bao giờ đưa danh sách sự thật vào text trả về nguyên văn |
| Chấm LLM dao động | Mất tin tưởng | Kết hợp phần tất định (tỉ lệ khai thác, độ phủ checklist, test pass) |
