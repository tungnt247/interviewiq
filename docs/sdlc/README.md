# Quy trình phát triển có AI (AI-assisted SDLC)

AI làm phần lớn công việc ở mọi pha; **con người duyệt ở mỗi cổng**. Mỗi pha do một agent chuyên trách (`.claude/agents/`), gọi qua skill (`.claude/skills/`), để lại tài liệu trong `docs/features/FEAT-NNN-<slug>/` để review và truy vết.

```mermaid
flowchart LR
  I([Ý tưởng / ticket]) --> R[01 Requirements<br/>requirements-analyst]
  R -->|👤 approve| D[02 Design<br/>solution-architect]
  D -->|👤 approve| C[03 Code design<br/>code-designer]
  C -->|👤 approve| IM[Implement<br/>backend- & frontend-implementer]
  C --> TP[04 Test plan + tests<br/>test-designer]
  IM --> QA[05 Test report<br/>qa-runner]
  TP --> QA
  QA -->|👤 approve| RV[Review<br/>code-reviewer + Claude PR review]
  RV -->|👤 PR approve + merge| REL[06 Release<br/>release-manager]
  REL --> STG[CI: deploy staging tự động<br/>smoke test]
  STG -->|👤 approve environment production| PROD[Deploy production<br/>ECS rolling + circuit breaker]
```

## Các pha

| Pha | Lệnh | Agent (model) | Đầu ra | Cổng người duyệt |
|---|---|---|---|---|
| Khởi tạo | `/sdlc "ý tưởng"` hoặc `sdlc.py new <slug> "<title>"` | — | thư mục + 6 template | — |
| 1. Requirements | `/sdlc-requirements FEAT-NNN [ghi chú/trả lời]` | requirements-analyst (opus) | `01-requirements.md`: user story, **AC-n** Given/When/Then, NFR có số, câu hỏi mở | `approve … requirements` |
| 2. Design | `/sdlc-design FEAT-NNN` | solution-architect (opus) | `02-design.md`: ADR, kiến trúc, dữ liệu, bảo mật, chi phí LLM, AC→thành phần | `approve … design` |
| 3. Code design | `/sdlc-code-design FEAT-NNN` | code-designer (opus) | `03-code-design.md`: file, API contract, model + migration, prompt + FakeLLM, task T1…Tn ↔ AC | `approve … code-design` |
| 4. Implement | `/sdlc-implement FEAT-NNN [T1 T2]` | backend-/frontend-implementer (sonnet) | code + test, lint/test/typecheck/build xanh | review PR |
| 5. Test | `/sdlc-test FEAT-NNN` | test-designer → qa-runner (agent khác nhau) | `04-test-plan.md` (TC-n ↔ AC), test tự động có marker, `05-test-report.md` | `approve … test-plan`, `test-report` |
| Review | `/sdlc-review FEAT-NNN` + workflow `claude-review.yml` trên PR | code-reviewer (opus, chỉ đọc) | danh sách blocker/should-fix/nit | approve PR |
| 6. Release | `/sdlc-release FEAT-NNN` | release-manager (sonnet) | `06-release.md`, mô tả PR | `approve … release` |
| Deploy | merge `main` | GitHub Actions | staging tự động → production sau khi người duyệt environment | GitHub environment `production` |

`/sdlc FEAT-NNN` tự tìm pha tiếp theo, chạy đúng một pha rồi dừng chờ duyệt.

## Cách người duyệt
```bash
python3 tools/sdlc/sdlc.py status                      # bảng trạng thái
# đọc tài liệu, sửa/ghi chú trực tiếp nếu cần; muốn AI sửa: /sdlc-requirements FEAT-001 "trả lời câu hỏi mở: ..."
python3 tools/sdlc/sdlc.py approve FEAT-001 requirements --by tzung
```
`approve` từ chối nếu tài liệu chưa ở `in-review` hoặc còn `TODO`.

## Rào chắn (guardrails)

| Cơ chế | Chặn điều gì | Ở đâu |
|---|---|---|
| Gate trong skill (`!sdlc.py gate`) | Chạy pha khi pha trước chưa duyệt (lệnh lỗi → skill không chạy) | `.claude/skills/*` |
| Permission `deny` | AI tự `approve`, `git push`, merge PR, `terraform apply`, `aws`, đọc `.env`/tfvars/secret | `.claude/settings.json` |
| Hook `PreToolUse` | Ghi `status: approved` vào tài liệu; sửa migration đã commit; sửa file secret | `.claude/hooks/guard.py` |
| Hook `PostToolUse` | Code Python chưa format / lỗi lint (báo lại cho Claude) | `.claude/hooks/format.sh` |
| Hook `Stop` | Kết thúc lượt khi backend đang đỏ | `.claude/hooks/stop-check.sh` |
| Agent tách vai | Người viết test ≠ người chạy test ≠ người review code | `.claude/agents/*` |
| CI `sdlc-check` | AC thiếu test (trace), tài liệu feature có thay đổi nhưng thiếu front matter | `.github/workflows/ci.yml` |
| Environment `production` | Deploy prod khi chưa có người duyệt | GitHub → Settings → Environments |

## Truy vết AC → TC → test
- AC định nghĩa trong `01-requirements.md` (`- AC-3: Given … When … Then …`).
- TC trong bảng `04-test-plan.md` (`| TC-5 | AC-3, AC-4 | …`).
- Test tự động: `@pytest.mark.ac("FEAT-001:AC-3", "FEAT-001:TC-5")` (backend) hoặc `// @ac FEAT-001:TC-5` (E2E).
- `python3 tools/sdlc/sdlc.py trace FEAT-001 --strict` → bảng + lỗi nếu có AC chưa được test; CI chạy lệnh này cho mọi feature có `04-test-plan.md` đã duyệt.

## Dùng trên GitHub
- Mở PR → `claude-review.yml` review theo checklist bảo mật/thiết kế (1 comment cố định, cập nhật mỗi lần push).
- Comment `@claude …` trên issue/PR → `claude.yml` (vd. "@claude viết requirements cho issue này theo docs/sdlc/templates"). Agent trên CI dùng cùng `CLAUDE.md` và `.claude/`, nên cùng rào chắn.

## Khi nào không cần quy trình đầy đủ
Sửa lỗi nhỏ, refactor không đổi hành vi, nâng version thư viện: PR thường + review + CI. Nếu thay đổi hành vi người dùng thấy, hoặc đụng dữ liệu/bảo mật → dùng `/sdlc`.
