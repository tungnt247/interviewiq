---
feature: {{FEATURE}}
title: {{TITLE}}
phase: release
status: draft
owner: release-manager
approved_by:
approved_at:
---

# {{FEATURE}} — {{TITLE}}: Release plan

## 1. Changelog (người dùng đọc)
TODO

## 2. Thay đổi kỹ thuật
| Hạng mục | Chi tiết |
|---|---|
| Migration | TODO (tương thích ngược? chạy trước khi đổi code?) |
| Config / secret mới | TODO |
| Feature flag | TODO |

## 3. Rollout
1. Merge → CI xanh → tự deploy **staging** → smoke test
2. Người duyệt approve environment **production** trên GitHub
3. Theo dõi 30 phút: error rate, p95, chi phí LLM

## 4. Rollback
TODO (ECS circuit breaker tự rollback task lỗi; migration down? flag off?)

## 5. Giám sát sau phát hành
| Metric | Ngưỡng cảnh báo |
|---|---|
