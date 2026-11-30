variable "env" {
  description = "staging | production"
  type        = string
}
variable "region" { type = string }
variable "github_repo" {
  description = "owner/repo allowed to deploy this environment via GitHub OIDC"
  type        = string
}
variable "github_oidc_provider_arn" { type = string }
variable "ecr_repository_url" { type = string }
variable "ecr_repository_arn" { type = string }

variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}
variable "single_nat_gateway" {
  description = "true = cheaper (staging), false = one NAT per AZ (production)"
  type        = bool
  default     = true
}

variable "api_domain" { type = string }         # api.example.vn
variable "web_domain" { type = string }         # app.example.vn
variable "api_certificate_arn" { type = string } # ACM, same region as the ALB
variable "web_certificate_arn" { type = string } # ACM in us-east-1 (CloudFront)

variable "db_instance_class" {
  type    = string
  default = "db.t4g.medium"
}
variable "db_multi_az" {
  type    = bool
  default = false
}
variable "db_allocated_storage_gb" {
  type    = number
  default = 50
}
variable "redis_node_type" {
  type    = string
  default = "cache.t4g.small"
}

variable "api_cpu" {
  type    = number
  default = 512
}
variable "api_memory" {
  type    = number
  default = 1024
}
variable "api_min" {
  type    = number
  default = 1
}
variable "api_max" {
  type    = number
  default = 4
}
variable "worker_min" {
  type    = number
  default = 1
}
variable "worker_max" {
  type    = number
  default = 4
}
variable "agent_count" {
  description = "LiveKit interviewer agents (each handles several rooms)"
  type        = number
  default     = 1
}

variable "livekit_url" {
  description = "LiveKit Cloud project URL, e.g. wss://xxx.livekit.cloud"
  type        = string
}
variable "llm_model_fast" {
  type    = string
  default = "claude-haiku-5-5"
}
variable "llm_model_smart" {
  type    = string
  default = "claude-sonnet-5-5"
}
variable "log_retention_days" {
  type    = number
  default = 30
}
