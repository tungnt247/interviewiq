terraform {
  required_version = ">= 1.10" # S3 backend native locking (use_lockfile)
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.70"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

locals {
  name = "interviewiq-${var.env}"
  prod = var.env == "production"
  tags = { app = "interviewiq", env = var.env, managed-by = "terraform" }
}

data "aws_availability_zones" "this" { state = "available" }
data "aws_caller_identity" "this" {}

# ---------------------------------------------------------------- network
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.13"

  name                 = local.name
  cidr                 = var.vpc_cidr
  azs                  = slice(data.aws_availability_zones.this.names, 0, 2)
  public_subnets       = [cidrsubnet(var.vpc_cidr, 8, 0), cidrsubnet(var.vpc_cidr, 8, 1)]
  private_subnets      = [cidrsubnet(var.vpc_cidr, 8, 10), cidrsubnet(var.vpc_cidr, 8, 11)]
  database_subnets     = [cidrsubnet(var.vpc_cidr, 8, 20), cidrsubnet(var.vpc_cidr, 8, 21)]
  enable_nat_gateway   = true
  single_nat_gateway   = var.single_nat_gateway
  enable_dns_hostnames = true
  tags                 = local.tags
}

resource "aws_security_group" "alb" {
  name   = "${local.name}-alb"
  vpc_id = module.vpc.vpc_id
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = local.tags
}

resource "aws_security_group" "app" {
  name        = "${local.name}-app"
  description = "api, worker, agent and migration tasks"
  vpc_id      = module.vpc.vpc_id
  ingress {
    from_port       = 8000
    to_port         = 8000
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }
  egress { # LLM API, LiveKit Cloud, S3, Secrets Manager
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = local.tags
}

resource "aws_security_group" "data" {
  name   = "${local.name}-data"
  vpc_id = module.vpc.vpc_id
  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.app.id]
  }
  ingress {
    from_port       = 6379
    to_port         = 6379
    protocol        = "tcp"
    security_groups = [aws_security_group.app.id]
  }
  tags = local.tags
}

# ---------------------------------------------------------------- data stores
resource "aws_db_parameter_group" "pg" {
  name   = "${local.name}-pg16"
  family = "postgres16"
  parameter {
    name  = "rds.force_ssl"
    value = "1"
  }
  tags = local.tags
}

resource "aws_db_instance" "pg" {
  identifier                    = local.name
  engine                        = "postgres"
  engine_version                = "16"
  instance_class                = var.db_instance_class
  allocated_storage             = var.db_allocated_storage_gb
  max_allocated_storage         = var.db_allocated_storage_gb * 4
  storage_encrypted             = true
  db_name                       = "interviewiq"
  username                      = "interviewiq"
  manage_master_user_password   = true # password lives in Secrets Manager, rotated by RDS
  multi_az                      = var.db_multi_az
  db_subnet_group_name          = module.vpc.database_subnet_group_name
  vpc_security_group_ids        = [aws_security_group.data.id]
  parameter_group_name          = aws_db_parameter_group.pg.name
  backup_retention_period       = local.prod ? 14 : 3
  deletion_protection           = local.prod
  skip_final_snapshot           = !local.prod
  final_snapshot_identifier     = local.prod ? "${local.name}-final" : null
  performance_insights_enabled  = true
  auto_minor_version_upgrade    = true
  apply_immediately             = !local.prod
  copy_tags_to_snapshot         = true
  enabled_cloudwatch_logs_exports = ["postgresql"]
  tags                          = local.tags
}

resource "aws_elasticache_subnet_group" "redis" {
  name       = local.name
  subnet_ids = module.vpc.private_subnets
}

resource "aws_elasticache_replication_group" "redis" {
  replication_group_id       = local.name
  description                = "InterviewIQ interview state + arq queue"
  engine                     = "redis"
  engine_version             = "7.1"
  node_type                  = var.redis_node_type
  num_cache_clusters         = local.prod ? 2 : 1
  automatic_failover_enabled = local.prod
  subnet_group_name          = aws_elasticache_subnet_group.redis.name
  security_group_ids         = [aws_security_group.data.id]
  at_rest_encryption_enabled = true
  transit_encryption_enabled = true
  tags                       = local.tags
}

resource "random_id" "suffix" {
  byte_length = 3
}

# CVs, JDs, whiteboards, background images: private, encrypted, versioned.
resource "aws_s3_bucket" "documents" {
  bucket = "${local.name}-documents-${random_id.suffix.hex}"
  tags   = local.tags
}
resource "aws_s3_bucket_public_access_block" "documents" {
  bucket                  = aws_s3_bucket.documents.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_server_side_encryption_configuration" "documents" {
  bucket = aws_s3_bucket.documents.id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "aws:kms" }
  }
}
resource "aws_s3_bucket_versioning" "documents" {
  bucket = aws_s3_bucket.documents.id
  versioning_configuration { status = "Enabled" }
}
resource "aws_s3_bucket_lifecycle_configuration" "documents" {
  bucket = aws_s3_bucket.documents.id
  rule {
    id     = "expire-old-versions"
    status = "Enabled"
    filter {}
    noncurrent_version_expiration { noncurrent_days = 30 }
  }
}

# App secrets: values are set out-of-band (console / CLI), never in Terraform state.
resource "aws_secretsmanager_secret" "app" {
  name = "${local.name}/app"
  tags = local.tags
}
resource "aws_secretsmanager_secret_version" "app" {
  secret_id = aws_secretsmanager_secret.app.id
  secret_string = jsonencode({
    JWT_SECRET         = "set-me"
    ANTHROPIC_API_KEY  = "set-me"
    LIVEKIT_API_KEY    = "set-me"
    LIVEKIT_API_SECRET = "set-me"
  })
  lifecycle { ignore_changes = [secret_string] }
}
