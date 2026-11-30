---
feature: {{FEATURE}}
title: {{TITLE}}
phase: code-design
status: draft
owner: code-designer
approved_by:
approved_at:
---

# {{FEATURE}} — {{TITLE}}: Code design

## 1. Danh sách file
| File | Mới/Sửa | Nội dung |
|---|---|---|
| backend/app/modules/<x>/service.py | Mới | TODO |

## 2. API contract
```http
POST /TODO
```
```jsonc
// request / response, mã lỗi (400/403/404/409/422)
```

## 3. Data model & migration
```python
# SQLAlchemy model(s); migration alembic/versions/00NN_<slug>.py (server_default cho cột NOT NULL)
```

## 4. Prompt / LLM
| Task name | Tier | Input | Output schema (Pydantic) | FakeLLM responder |
|---|---|---|---|---|

## 5. Frontend
| Thành phần | Vị trí | Ghi chú (web / mobile) |
|---|---|---|

## 6. Kế hoạch triển khai (task nhỏ, mỗi task ≤ ½ ngày)
| # | Task | AC | Agent |
|---|---|---|---|
| T1 | TODO | AC-1 | backend-implementer |

## 7. Feature flag & tương thích ngược
TODO
