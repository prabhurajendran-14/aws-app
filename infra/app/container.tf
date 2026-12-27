# The container on ECS, and how a release replaces it.

locals {
  port = 8000

  # The setting the container gets, and the parameter it comes from. The owner makes the parameters by hand. There must
  # be no data source for them here, because that would copy the values into Terraform's state.
  secrets = {
    ANTHROPIC_API_KEY   = "anthropic-api-key"
    DOCQA_ACCESS_CODE   = "access-code"
    LANGFUSE_PUBLIC_KEY = "langfuse-public-key"
    LANGFUSE_SECRET_KEY = "langfuse-secret-key"
  }

  settings = {
    AWS_DEFAULT_REGION = local.region
    DOCQA_BUCKET       = aws_s3_bucket.documents.id
    DOCQA_STORAGE      = "aws"
    DOCQA_TABLE        = aws_dynamodb_table.runs.name
    LANGFUSE_BASE_URL  = var.langfuse_base_url
  }
}

resource "aws_cloudwatch_log_group" "app" {
  name              = local.name
  retention_in_days = 30
}

resource "aws_ecs_cluster" "main" {
  name = local.name
}

resource "aws_ecs_task_definition" "app" {
  family                   = local.name
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 512  # half a processor
  memory                   = 1024 # MB

  # Both are in infra/bootstrap (decision 0011).
  execution_role_arn = "arn:aws:iam::${local.account}:role/${local.name}-startup"
  task_role_arn      = "arn:aws:iam::${local.account}:role/${local.name}-app"

  # Keeps the earlier versions. ECS can only go back to one that still exists.
  skip_destroy = true

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "ARM64"
  }

  container_definitions = jsonencode([{
    name         = "app"
    image        = "${local.account}.dkr.ecr.${local.region}.amazonaws.com/${local.name}:${var.image_tag}"
    essential    = true
    portMappings = [{ containerPort = local.port, protocol = "tcp" }]
    stopTimeout  = 120 # seconds to finish a check, the most that Fargate allows

    environment = [for name, value in local.settings : { name = name, value = value }]
    secrets = [for name, parameter in local.secrets : {
      name      = name
      valueFrom = "arn:aws:ssm:${local.region}:${local.account}:parameter/${local.name}/${parameter}"
    }]

    # The app can write only to /tmp. That is in memory, so it is part of the 1024 MB above.
    readonlyRootFilesystem = true
    linuxParameters = {
      tmpfs = [{ containerPath = "/tmp", size = 256, mountOptions = ["nosuid", "nodev", "noexec"] }]
    }

    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.app.name
        "awslogs-region"        = local.region
        "awslogs-stream-prefix" = "app"
      }
    }
  }])
}

resource "aws_ecs_service" "app" {
  name                   = local.name
  cluster                = aws_ecs_cluster.main.id
  task_definition        = aws_ecs_task_definition.app.arn
  launch_type            = "FARGATE"
  enable_execute_command = false

  # A release: the new container starts beside the old one, and the old one stops when the new one is healthy.
  desired_count                      = 1
  deployment_minimum_healthy_percent = 100
  deployment_maximum_percent         = 200
  health_check_grace_period_seconds  = 60

  # After three failed starts ECS goes back to the version before.
  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  # Terraform waits for the result. Without this the pipeline would be green before ECS has gone back.
  wait_for_steady_state = true

  timeouts {
    create = "30m"
    update = "30m"
  }

  network_configuration {
    subnets          = aws_subnet.public[*].id
    security_groups  = [aws_security_group.container.id]
    assign_public_ip = true # to call out. See network.tf
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.container.arn
    container_name   = "app"
    container_port   = local.port
  }

  # The container cannot start without a way out, and ECS needs a load balancer that already listens.
  depends_on = [
    aws_lb_listener.http,
    aws_route.internet,
    aws_route_table_association.public,
    aws_vpc_security_group_egress_rule.to_internet,
  ]
}
