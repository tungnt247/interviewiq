# ---------------------------------------------------------------- ECS: api, worker, agent (one image)
resource "aws_ecs_cluster" "this" {
  name = local.name
  setting {
    name  = "containerInsights"
    value = "enabled"
  }
  tags = local.tags
}

resource "aws_cloudwatch_log_group" "svc" {
  for_each          = toset(["api", "worker", "agent"])
  name              = "/ecs/${local.name}/${each.key}"
  retention_in_days = var.log_retention_days
  tags              = local.tags
}

locals {
  image = "${var.ecr_repository_url}:bootstrap" # CI replaces the image on every deploy

  environment = [
    { name = "ENV", value = local.prod ? "prod" : "staging" },
    { name = "DB_HOST", value = aws_db_instance.pg.address },
    { name = "DB_NAME", value = "interviewiq" },
    { name = "DB_USER", value = "interviewiq" },
    { name = "REDIS_URL", value = "rediss://${aws_elasticache_replication_group.redis.primary_endpoint_address}:6379/0" },
    { name = "STATE_BACKEND", value = "redis" },
    { name = "QUEUE_BACKEND", value = "arq" },
    { name = "STORAGE_BACKEND", value = "s3" },
    { name = "S3_BUCKET", value = aws_s3_bucket.documents.bucket },
    { name = "AWS_DEFAULT_REGION", value = var.region },
    { name = "LLM_PROVIDER", value = "anthropic" },
    { name = "LLM_MODEL_FAST", value = var.llm_model_fast },
    { name = "LLM_MODEL_SMART", value = var.llm_model_smart },
    { name = "LIVEKIT_URL", value = var.livekit_url },
    { name = "PUBLIC_API_URL", value = "https://${var.api_domain}" },
    { name = "CORS_ORIGINS", value = jsonencode(["https://${var.web_domain}", "capacitor://localhost", "https://localhost"]) },
  ]
  secrets = concat(
    [{ name = "DB_PASSWORD", valueFrom = "${aws_db_instance.pg.master_user_secret[0].secret_arn}:password::" }],
    [for k in ["JWT_SECRET", "ANTHROPIC_API_KEY", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET"] :
    { name = k, valueFrom = "${aws_secretsmanager_secret.app.arn}:${k}::" }]
  )

  services = {
    api = {
      cpu     = var.api_cpu
      memory  = var.api_memory
      command = ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--proxy-headers", "--forwarded-allow-ips", "*"]
      port    = 8000
    }
    worker = {
      cpu     = 512
      memory  = 1024
      command = ["arq", "app.workers.main.WorkerSettings"]
      port    = null
    }
    agent = {
      cpu     = 1024
      memory  = 2048
      command = ["python", "-m", "app.modules.interviews.realtime.agent", "start"]
      port    = null
    }
  }
}

resource "aws_ecs_task_definition" "svc" {
  for_each                 = local.services
  family                   = "${local.name}-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = each.value.cpu
  memory                   = each.value.memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn
  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "X86_64"
  }
  container_definitions = jsonencode([{
    name         = each.key
    image        = local.image
    essential    = true
    command      = each.value.command
    environment  = local.environment
    secrets      = local.secrets
    portMappings = each.value.port == null ? [] : [{ containerPort = each.value.port, protocol = "tcp" }]
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.svc[each.key].name
        awslogs-region        = var.region
        awslogs-stream-prefix = each.key
      }
    }
    healthCheck = each.value.port == null ? null : {
      command     = ["CMD-SHELL", "python -c \"import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://localhost:8000/healthz',timeout=3).status==200 else 1)\""]
      interval    = 15
      timeout     = 5
      retries     = 3
      startPeriod = 20
    }
  }])
  # CI registers new revisions with a new image; Terraform owns everything else.
  lifecycle { ignore_changes = [container_definitions] }
  tags = local.tags
}

resource "aws_ecs_service" "svc" {
  for_each               = local.services
  name                   = "${local.name}-${each.key}"
  cluster                = aws_ecs_cluster.this.id
  task_definition        = aws_ecs_task_definition.svc[each.key].arn
  desired_count          = each.key == "api" ? var.api_min : each.key == "worker" ? var.worker_min : var.agent_count
  launch_type            = "FARGATE"
  enable_execute_command = !local.prod
  propagate_tags         = "SERVICE"

  network_configuration {
    subnets         = module.vpc.private_subnets
    security_groups = [aws_security_group.app.id]
  }

  deployment_circuit_breaker { # failed rollout → automatic rollback to the last healthy revision
    enable   = true
    rollback = true
  }
  deployment_minimum_healthy_percent = 100
  deployment_maximum_percent         = 200

  dynamic "load_balancer" {
    for_each = each.value.port == null ? [] : [1]
    content {
      target_group_arn = aws_lb_target_group.api.arn
      container_name   = each.key
      container_port   = each.value.port
    }
  }
  health_check_grace_period_seconds = each.value.port == null ? null : 30

  lifecycle { ignore_changes = [task_definition, desired_count] } # CI deploys, autoscaling scales
  tags = local.tags
}

# ---------------------------------------------------------------- ALB for the API (SSE needs long idle timeout)
resource "aws_lb" "api" {
  name                       = local.name
  load_balancer_type         = "application"
  subnets                    = module.vpc.public_subnets
  security_groups            = [aws_security_group.alb.id]
  idle_timeout               = 300
  drop_invalid_header_fields = true
  enable_deletion_protection = local.prod
  tags                       = local.tags
}

resource "aws_lb_target_group" "api" {
  name                 = "${local.name}-api"
  port                 = 8000
  protocol             = "HTTP"
  target_type          = "ip"
  vpc_id               = module.vpc.vpc_id
  deregistration_delay = 30
  health_check {
    path                = "/healthz"
    healthy_threshold   = 2
    unhealthy_threshold = 3
    interval            = 15
  }
  tags = local.tags
}

resource "aws_lb_listener" "https" {
  load_balancer_arn = aws_lb.api.arn
  port              = 443
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"
  certificate_arn   = var.api_certificate_arn
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.api.arn
  }
}

# ---------------------------------------------------------------- autoscaling
resource "aws_appautoscaling_target" "svc" {
  for_each           = { api = [var.api_min, var.api_max], worker = [var.worker_min, var.worker_max] }
  service_namespace  = "ecs"
  resource_id        = "service/${aws_ecs_cluster.this.name}/${aws_ecs_service.svc[each.key].name}"
  scalable_dimension = "ecs:service:DesiredCount"
  min_capacity       = each.value[0]
  max_capacity       = each.value[1]
}

resource "aws_appautoscaling_policy" "cpu" {
  for_each           = aws_appautoscaling_target.svc
  name               = "${local.name}-${each.key}-cpu"
  policy_type        = "TargetTrackingScaling"
  service_namespace  = each.value.service_namespace
  resource_id        = each.value.resource_id
  scalable_dimension = each.value.scalable_dimension
  target_tracking_scaling_policy_configuration {
    target_value = 60
    predefined_metric_specification {
      predefined_metric_type = "ECSServiceAverageCPUUtilization"
    }
  }
}

# ---------------------------------------------------------------- alarms
resource "aws_cloudwatch_metric_alarm" "api_5xx" {
  alarm_name          = "${local.name}-api-5xx"
  namespace           = "AWS/ApplicationELB"
  metric_name         = "HTTPCode_Target_5XX_Count"
  dimensions          = { LoadBalancer = aws_lb.api.arn_suffix, TargetGroup = aws_lb_target_group.api.arn_suffix }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 20
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
}

resource "aws_cloudwatch_metric_alarm" "api_latency" {
  alarm_name          = "${local.name}-api-p95"
  namespace           = "AWS/ApplicationELB"
  metric_name         = "TargetResponseTime"
  dimensions          = { LoadBalancer = aws_lb.api.arn_suffix, TargetGroup = aws_lb_target_group.api.arn_suffix }
  extended_statistic  = "p95"
  period              = 300
  evaluation_periods  = 2
  threshold           = 5 # seconds; SSE answer streams are long-lived, so keep this loose
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
}
