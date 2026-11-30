---
feature: FEAT-001
title: Mô phỏng quy trình SDLC (SDLC Simulation)
phase: release
status: draft
owner: release-manager
approved_by:
approved_at:
---

# FEAT-001 — Mô phỏng quy trình SDLC: Release plan

> Bản nháp — chỉ hoàn thiện sau khi `05-test-report.md` được duyệt (`/sdlc-release FEAT-001`).

## 1. Changelog (người dùng đọc)
- **vi:** Mới: *Mô phỏng SDLC* — đi trọn một case thực tế từ hỏi làm rõ yêu cầu với stakeholder AI, thiết kế, lập trình, viết test case đến kế hoạch triển khai; chấm điểm từng pha và báo cáo mức sẵn sàng theo cấp độ.
- **en:** New: *SDLC simulation* — work through a realistic case end to end (clarify requirements with an AI stakeholder, design, code, test cases, release plan) with per-stage scoring and a readiness report.

## 2. Thay đổi kỹ thuật
| Hạng mục | Chi tiết |
|---|---|
| Migration | `0005_sdlc_simulation`: chỉ tạo bảng mới `sdlc_sessions` (+ 2 index) → tương thích ngược, chạy trước khi đổi code (bước migration trong `deploy-env.yml`) |
| Config / secret mới | Không |
| Feature flag | Không (tính năng tách biệt, chỉ thêm endpoint + màn hình) |
| Chi phí | ≤ 23 LLM call/phiên (NFR-1) — theo dõi theo task `sdlc.*` |

## 3. Rollout
1. Merge → CI xanh → `deploy.yml` tự deploy **staging** → smoke test + chạy tay 1 phiên với LLM thật
2. Người duyệt approve environment **production**
3. Theo dõi 30 phút: tỉ lệ 5xx `/sdlc*`, p95 nộp pha, chi phí token `sdlc.*`

## 4. Rollback
ECS circuit breaker tự rollback khi task không healthy. Lỗi chức năng: chạy lại `Deploy` với commit trước — bảng `sdlc_sessions` để nguyên (code cũ không dùng tới), không downgrade DB.

## 5. Giám sát sau phát hành
| Metric | Ngưỡng cảnh báo |
|---|---|
| 5xx trên `/sdlc*` | > 1% trong 10 phút |
| p95 `POST /sdlc/{id}/stages/*/submit` | > 15 s |
| Lỗi `LLMOutputError` task `sdlc.*` | > 2% |
