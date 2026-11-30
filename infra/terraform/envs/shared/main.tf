# Account-level resources shared by all environments: ECR, GitHub OIDC provider, image-build role.
terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.70" }
  }
  backend "s3" {
    bucket       = "interviewiq-tfstate"        # create once by hand, versioning on
    key          = "shared/terraform.tfstate"
    region       = "ap-southeast-1"
    use_lockfile = true
    encrypt      = true
  }
}

variable "region" {
  type    = string
  default = "ap-southeast-1" # Singapore — closest AWS region with full service set for VN users
}
variable "github_repo" { type = string } # "owner/repo"

provider "aws" { region = var.region }

resource "aws_ecr_repository" "backend" {
  name                 = "interviewiq-backend"
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration { scan_on_push = true }
  encryption_configuration { encryption_type = "KMS" }
}

resource "aws_ecr_lifecycle_policy" "backend" {
  repository = aws_ecr_repository.backend.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "keep last 50 images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 50 }
      action       = { type = "expire" }
    }]
  })
}

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

data "aws_iam_policy_document" "build_assume" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:${var.github_repo}:environment:build"]
    }
  }
}

resource "aws_iam_role" "build" {
  name               = "interviewiq-github-build"
  assume_role_policy = data.aws_iam_policy_document.build_assume.json
}

resource "aws_iam_role_policy" "build" {
  name = "ecr-push"
  role = aws_iam_role.build.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["ecr:GetAuthorizationToken"], Resource = "*" },
      {
        Effect = "Allow"
        Action = ["ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart",
        "ecr:CompleteLayerUpload", "ecr:PutImage", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
        Resource = aws_ecr_repository.backend.arn
      },
    ]
  })
}

output "ecr_repository_url" { value = aws_ecr_repository.backend.repository_url }
output "ecr_repository_arn" { value = aws_ecr_repository.backend.arn }
output "github_oidc_provider_arn" { value = aws_iam_openid_connect_provider.github.arn }
output "github_build_environment_variables" {
  value = { AWS_REGION = var.region, AWS_BUILD_ROLE_ARN = aws_iam_role.build.arn }
}
