# Copy these into the GitHub environment (Settings → Environments → <env> → Variables).
output "github_environment_variables" {
  value = {
    AWS_REGION             = var.region
    AWS_DEPLOY_ROLE_ARN    = aws_iam_role.deploy.arn
    ECS_CLUSTER            = aws_ecs_cluster.this.name
    MIGRATE_SUBNETS        = join(",", module.vpc.private_subnets)
    MIGRATE_SECURITY_GROUP = aws_security_group.app.id
    WEB_BUCKET             = aws_s3_bucket.web.bucket
    CLOUDFRONT_ID          = aws_cloudfront_distribution.web.id
    API_URL                = "https://${var.api_domain}"
    APP_URL                = "https://${var.web_domain}"
  }
}

output "dns_records" {
  description = "Create these CNAME/ALIAS records at your DNS provider"
  value = {
    (var.api_domain) = aws_lb.api.dns_name
    (var.web_domain) = aws_cloudfront_distribution.web.domain_name
  }
}

output "app_secret_name" {
  description = "Fill JWT_SECRET, ANTHROPIC_API_KEY, LIVEKIT_API_KEY, LIVEKIT_API_SECRET here"
  value       = aws_secretsmanager_secret.app.name
}
