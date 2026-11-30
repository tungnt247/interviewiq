# Hạ tầng AWS (managed) + CI/CD

```mermaid
flowchart LR
  subgraph GitHub
    PR[Pull request] --> CI[ci.yml: lint · test · migrations on Postgres · typecheck · build · E2E · SDLC trace]
    PR --> CR[claude-review.yml]
    M[merge main] --> D[deploy.yml]
  end
  D -->|OIDC role: build| ECR[(ECR image)]
  D -->|OIDC role: staging| STG
  STG -->|👤 approve environment production| PROD
  subgraph AWS ap-southeast-1 — mỗi môi trường
    CF[CloudFront + S3: web SPA] 
    ALB[ALB :443] --> API[ECS Fargate: api]
    W[ECS: worker arq] 
    AG[ECS: LiveKit agent]
    API & W & AG --> RDS[(RDS Postgres 16)] & RED[(ElastiCache Redis TLS)] & S3D[(S3 documents, KMS)]
    API & W & AG --> SM[Secrets Manager]
  end
  AG <--> LK[LiveKit Cloud]
  API & W & AG --> LLM[Anthropic API]
```

| Thành phần | Dịch vụ | Staging | Production |
|---|---|---|---|
| API / worker / agent | ECS Fargate (1 image, 3 service), circuit breaker tự rollback | 1 / 1 / 1 task | 2–10 / 2–8 / 2, autoscale CPU 60% |
| Database | RDS Postgres 16, mật khẩu do RDS quản lý trong Secrets Manager, `rds.force_ssl` | t4g.medium, single-AZ | r7g.large, Multi-AZ, deletion protection, backup 14 ngày |
| State + queue | ElastiCache Redis 7 (TLS, `rediss://`) | 1 node | 2 node, failover |
| File | S3 private, KMS, versioning | | |
| Web | S3 + CloudFront (OAC, HSTS, SPA fallback) | | |
| Video | LiveKit Cloud (managed) — agent kết nối ra ngoài | | |
| Mobile | Fastlane → Play internal / TestFlight (`mobile.yml`, chạy tay) | | |

## Thiết lập lần đầu (người làm, ~1 giờ)

1. **State bucket** (một lần): `aws s3api create-bucket --bucket interviewiq-tfstate --region ap-southeast-1 --create-bucket-configuration LocationConstraint=ap-southeast-1` rồi bật versioning.
2. **Shared** (ECR, GitHub OIDC provider, role build):
   ```bash
   cd infra/terraform/envs/shared && cp terraform.tfvars.example terraform.tfvars   # sửa github_repo
   terraform init && terraform apply
   ```
3. **Chứng chỉ**: ACM cho `api.<domain>` ở ap-southeast-1 và `app.<domain>` ở **us-east-1** (CloudFront).
4. **Staging** rồi **production**:
   ```bash
   cd ../staging && cp terraform.tfvars.example terraform.tfvars && terraform init && terraform apply
   terraform output   # github_environment_variables, dns_records, app_secret_name
   ```
5. **Secret ứng dụng**: điền `JWT_SECRET` (≥ 32 ký tự ngẫu nhiên), `ANTHROPIC_API_KEY`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` vào secret `interviewiq-<env>/app` (console hoặc `aws secretsmanager put-secret-value`). Terraform không bao giờ giữ giá trị thật. App từ chối khởi động ở staging/prod nếu JWT secret yếu.
6. **DNS**: tạo CNAME/ALIAS theo `dns_records`.
7. **GitHub → Settings → Environments**:
   | Environment | Variables | Bảo vệ |
   |---|---|---|
   | `build` | `AWS_REGION`, `AWS_BUILD_ROLE_ARN` (output shared) | chỉ nhánh `main` |
   | `staging` | output `github_environment_variables` của staging | chỉ nhánh `main` |
   | `production` | output của production | **Required reviewers** (≥ 1), chỉ `main`, có thể thêm wait timer |
   | `mobile-release` | `API_URL`; secrets keystore/Play/App Store Connect/match | Required reviewers |
   Secret repo: `ANTHROPIC_API_KEY` (cho Claude review / @claude).
8. **Lần deploy đầu**: chạy `Deploy` (workflow_dispatch). Trước đó các service ECS sẽ báo lỗi kéo image `:bootstrap` — bình thường.

## Mỗi lần phát hành
merge `main` → `deploy.yml`: CI đầy đủ → build image (tag = commit SHA, ECR immutable) → **staging**: migration (task một lần, `alembic upgrade head`, fail thì dừng) → cập nhật 3 service, chờ ổn định → web lên S3/CloudFront → smoke test → **production** chờ người duyệt → lặp lại các bước.

**Rollback**: (a) ECS tự rollback khi task mới không healthy (circuit breaker); (b) chạy lại `Deploy` với `ref` = commit cũ (`workflow_dispatch`); (c) migration theo kiểu expand → migrate → contract nên code cũ vẫn chạy với schema mới — không downgrade DB trên production.

## Quyền hạn & bảo mật
- Không có AWS access key dài hạn: GitHub OIDC, role theo **environment** (`repo:<org>/<repo>:environment:production`), nên credentials production chỉ được cấp sau khi có người duyệt.
- Role deploy chỉ được: đăng ký task definition, update/run task trong cluster của môi trường đó, PassRole 2 role task, ghi bucket web, invalidate CloudFront.
- Claude Code (local và trên GitHub) bị chặn `terraform apply`, `aws`, `git push`, merge PR (`.claude/settings.json`).

## Chưa kiểm chứng
Các file Terraform đã được parse cú pháp (python-hcl2) nhưng **chưa chạy `terraform validate/plan` và chưa apply** vào tài khoản AWS thật; workflow đã qua `actionlint` nhưng chưa chạy trên GitHub. Lần đầu hãy `terraform plan` ở staging và đọc kỹ.
