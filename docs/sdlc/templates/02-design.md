---
feature: {{FEATURE}}
title: {{TITLE}}
phase: design
status: draft
owner: solution-architect
approved_by:
approved_at:
---

# {{FEATURE}} — {{TITLE}}: Solution design

## 1. Tóm tắt
TODO (3–5 câu: giải pháp, module nào thay đổi, rủi ro lớn nhất)

## 2. Phương án đã cân nhắc (ADR)
| Phương án | Ưu | Nhược | Quyết định |
|---|---|---|---|
| A | | | |
| B | | | |

## 3. Kiến trúc
```mermaid
flowchart LR
  A[TODO] --> B
```

## 4. Luồng chính
```mermaid
sequenceDiagram
  participant U as User
  participant API
  U->>API: TODO
```

## 5. Dữ liệu
TODO: bảng mới/cột mới, kích thước, index, retention.

## 6. Bảo mật, quyền riêng tư, lạm dụng
TODO: authz (user chỉ từ JWT), dữ liệu nhạy cảm, prompt injection, rate limit, dữ liệu ẩn không lộ ra client.

## 7. Scale, chi phí & vận hành
TODO: LLM calls/phiên (tier fast/smart), queue vs inline, metric & alert.

## 8. Mapping AC → thành phần
| AC | Thành phần |
|---|---|

## 9. Rủi ro còn lại
TODO
