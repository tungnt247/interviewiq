terraform {
  required_version = ">= 1.10"
  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 5.70" }
    random = { source = "hashicorp/random", version = "~> 3.6" }
  }
  backend "s3" {
    bucket       = "interviewiq-tfstate"
    key          = "production/terraform.tfstate"
    region       = "ap-southeast-1"
    use_lockfile = true
    encrypt      = true
  }
}

variable "region" {
  type    = string
  default = "ap-southeast-1"
}
variable "github_repo" { type = string }
variable "api_domain" { type = string }
variable "web_domain" { type = string }
variable "api_certificate_arn" { type = string }
variable "web_certificate_arn" { type = string }
variable "livekit_url" { type = string }

provider "aws" {
  region = var.region
  default_tags { tags = { app = "interviewiq", env = "production" } }
}

data "terraform_remote_state" "shared" {
  backend = "s3"
  config = {
    bucket = "interviewiq-tfstate"
    key    = "shared/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

module "platform" {
  source    = "../../modules/platform"
  env                      = "production"
  region                   = var.region
  github_repo              = var.github_repo
  github_oidc_provider_arn = data.terraform_remote_state.shared.outputs.github_oidc_provider_arn
  ecr_repository_url       = data.terraform_remote_state.shared.outputs.ecr_repository_url
  ecr_repository_arn       = data.terraform_remote_state.shared.outputs.ecr_repository_arn

  vpc_cidr            = "10.30.0.0/16"
  single_nat_gateway  = false
  api_domain          = var.api_domain
  web_domain          = var.web_domain
  api_certificate_arn = var.api_certificate_arn
  web_certificate_arn = var.web_certificate_arn
  livekit_url         = var.livekit_url

  db_instance_class = "db.r7g.large"
  db_multi_az       = true
  redis_node_type   = "cache.r7g.large"
  api_min           = 2
  api_max           = 10
  worker_min        = 2
  worker_max        = 8
  agent_count       = 2
}

output "github_environment_variables" { value = module.platform.github_environment_variables }
output "dns_records" { value = module.platform.dns_records }
output "app_secret_name" { value = module.platform.app_secret_name }
