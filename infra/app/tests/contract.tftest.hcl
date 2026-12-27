# Compares the resources with docs/plans/aws-hosting.md and the code. No AWS is needed: every answer of AWS is made up.
# Run it in this folder: terraform init -backend=false, then terraform test

mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = { account_id = "000000000000" }
  }
  mock_resource "aws_lb" {
    defaults = { arn = "arn:aws:elasticloadbalancing:eu-west-2:000000000000:loadbalancer/app/docqa-dev/1" }
  }
  mock_resource "aws_lb_target_group" {
    defaults = { arn = "arn:aws:elasticloadbalancing:eu-west-2:000000000000:targetgroup/docqa-dev/1" }
  }
  mock_resource "aws_lb_listener" {
    defaults = { arn = "arn:aws:elasticloadbalancing:eu-west-2:000000000000:listener/app/docqa-dev/1/1" }
  }
  mock_resource "aws_ecs_cluster" {
    defaults = { id = "arn:aws:ecs:eu-west-2:000000000000:cluster/docqa-dev" }
  }
  mock_resource "aws_ecs_task_definition" {
    defaults = { arn = "arn:aws:ecs:eu-west-2:000000000000:task-definition/docqa-dev:1" }
  }
}

variables {
  image_tag = "0123456789abcdef0123456789abcdef01234567"
}

run "table_matches_the_code" {
  assert {
    condition = (
      aws_dynamodb_table.runs.hash_key == "run_id" && aws_dynamodb_table.runs.range_key == "part" &&
      { for a in aws_dynamodb_table.runs.attribute : a.name => a.type } == { run_id = "S", part = "S" }
    )
    error_message = "The keys must be run_id and part, both text."
  }

  # The code writes every key with this function, and every expiry in new().
  assert {
    condition = strcontains(
      file("../../backend/src/docqa/review/aws_stores.py"),
      "return typed({\"${aws_dynamodb_table.runs.hash_key}\": run_id, \"${aws_dynamodb_table.runs.range_key}\": part})",
    )
    error_message = "The keys in aws_stores.py are not the keys of the table."
  }

  assert {
    condition = (
      aws_dynamodb_table.runs.ttl[0].enabled && aws_dynamodb_table.runs.ttl[0].attribute_name == "expires_at" &&
      strcontains(
        file("../../backend/src/docqa/review/aws_stores.py"),
        "\"${aws_dynamodb_table.runs.ttl[0].attribute_name}\": expires_at"
      )
    )
    error_message = "The expiry field must be expires_at, in Terraform and in aws_stores.py."
  }

  assert {
    condition = (
      aws_dynamodb_table.runs.billing_mode == "PAY_PER_REQUEST" &&
      !strcontains(file("storage.tf"), "point_in_time_recovery")
    )
    error_message = "The table is paid per request and has no backups, because they would keep deleted text."
  }
}

run "container_gets_the_agreed_settings" {
  assert {
    condition = {
      for s in jsondecode(aws_ecs_task_definition.app.container_definitions)[0].environment : s.name => s.value
      } == {
      DOCQA_STORAGE      = "aws"
      DOCQA_BUCKET       = aws_s3_bucket.documents.id
      DOCQA_TABLE        = "docqa-dev"
      AWS_DEFAULT_REGION = "eu-west-2"
      LANGFUSE_BASE_URL  = "https://cloud.langfuse.com"
    }
    error_message = "The settings of the container are not those in the plan."
  }

  assert {
    condition = {
      for s in jsondecode(aws_ecs_task_definition.app.container_definitions)[0].secrets : s.name => s.valueFrom
      } == {
      ANTHROPIC_API_KEY   = "arn:aws:ssm:eu-west-2:000000000000:parameter/docqa-dev/anthropic-api-key"
      DOCQA_ACCESS_CODE   = "arn:aws:ssm:eu-west-2:000000000000:parameter/docqa-dev/access-code"
      LANGFUSE_PUBLIC_KEY = "arn:aws:ssm:eu-west-2:000000000000:parameter/docqa-dev/langfuse-public-key"
      LANGFUSE_SECRET_KEY = "arn:aws:ssm:eu-west-2:000000000000:parameter/docqa-dev/langfuse-secret-key"
    }
    error_message = "The secrets of the container are not those in the plan."
  }

  # AWS_DEFAULT_REGION is read by boto3 and not by our code.
  assert {
    condition = alltrue([
      for name in setsubtract(concat(keys(local.settings), keys(local.secrets)), ["AWS_DEFAULT_REGION"]) :
      strcontains(join("\n", [for f in ["config.py", "tracing.py"] : file("../../backend/src/docqa/${f}")]), "\"${name}\"")
    ])
    error_message = "The code does not read one of the settings."
  }

  # Such a data source would copy the values of the secrets into the state.
  assert {
    condition = length(local.secrets) == 4 && !anytrue([
      for f in fileset(".", "*.tf") : can(regex("(data|resource|ephemeral)\\s+\"aws_(ssm|secretsmanager)", file(f)))
    ])
    error_message = "Terraform must not read or make the secrets."
  }
}

run "container_and_release" {
  assert {
    condition = (
      aws_ecs_task_definition.app.cpu == "512" && aws_ecs_task_definition.app.memory == "1024" &&
      aws_ecs_task_definition.app.runtime_platform[0].cpu_architecture == "ARM64" &&
      aws_ecs_task_definition.app.skip_destroy &&
      aws_ecs_task_definition.app.execution_role_arn == "arn:aws:iam::000000000000:role/docqa-dev-startup" &&
      aws_ecs_task_definition.app.task_role_arn == "arn:aws:iam::000000000000:role/docqa-dev-app"
    )
    error_message = "The size, processor or roles of the container are wrong, or earlier versions are not kept."
  }

  assert {
    condition = alltrue([
      for c in jsondecode(aws_ecs_task_definition.app.container_definitions) :
      c.image == "000000000000.dkr.ecr.eu-west-2.amazonaws.com/docqa-dev:${var.image_tag}" &&
      c.stopTimeout == 120 && c.readonlyRootFilesystem && c.portMappings[0].containerPort == 8000
    ])
    error_message = "The image, the port, the time to stop or the read-only disk is wrong."
  }

  assert {
    condition = (
      aws_ecs_service.app.deployment_circuit_breaker[0].enable &&
      aws_ecs_service.app.deployment_circuit_breaker[0].rollback &&
      aws_ecs_service.app.wait_for_steady_state && aws_ecs_service.app.desired_count == 1 &&
      aws_ecs_service.app.deployment_minimum_healthy_percent == 100 &&
      aws_ecs_service.app.deployment_maximum_percent == 200 && !aws_ecs_service.app.enable_execute_command
    )
    error_message = "A failed release would not go back by itself, or the pipeline would not notice."
  }

  # The roles in infra/bootstrap allow exactly these names.
  assert {
    condition = alltrue([
      for name in [
        aws_ecs_cluster.main.name, aws_ecs_service.app.name, aws_ecs_task_definition.app.family, aws_lb.main.name,
        aws_lb_target_group.container.name, aws_dynamodb_table.runs.name, aws_cloudwatch_log_group.app.name,
      ] : name == "docqa-dev"
    ]) && aws_s3_bucket.documents.bucket_prefix == "docqa-dev-documents-"
    error_message = "A name is not the one that the roles allow."
  }
}

run "nobody_gets_around_cloudfront" {
  assert {
    condition = (
      aws_lb.main.internal && aws_lb_target_group.container.health_check[0].path == "/health" &&
      aws_vpc_security_group_ingress_rule.from_cloudfront.cidr_ipv4 == null &&
      aws_vpc_security_group_ingress_rule.from_cloudfront.prefix_list_id == data.aws_ec2_managed_prefix_list.cloudfront.id &&
      aws_vpc_security_group_ingress_rule.from_load_balancer.cidr_ipv4 == null &&
      aws_vpc_security_group_ingress_rule.from_load_balancer.referenced_security_group_id == aws_security_group.load_balancer.id
    )
    error_message = "Something other than CloudFront reaches the load balancer, or something other than that the container."
  }

  assert {
    condition = (
      aws_cloudfront_distribution.main.default_cache_behavior[0].viewer_protocol_policy == "redirect-to-https" &&
      aws_cloudfront_distribution.main.default_cache_behavior[0].cache_policy_id == data.aws_cloudfront_cache_policy.none.id &&
      data.aws_cloudfront_cache_policy.none.name == "Managed-CachingDisabled" &&
      data.aws_cloudfront_origin_request_policy.everything.name == "Managed-AllViewerAndCloudFrontHeaders-2022-06" &&
      [for b in aws_cloudfront_distribution.main.ordered_cache_behavior : b.path_pattern] == ["/assets/*"] &&
      length(aws_cloudfront_distribution.main.logging_config) == 0
    )
    error_message = "CloudFront would store something private, or not pass on what the app needs."
  }
}

run "documents_go_after_a_day" {
  assert {
    condition = (
      aws_s3_bucket_lifecycle_configuration.documents.rule[0].expiration[0].days == 1 &&
      aws_s3_bucket_lifecycle_configuration.documents.rule[0].status == "Enabled" &&
      !strcontains(file("storage.tf"), "aws_s3_bucket_versioning") && aws_s3_bucket.documents.force_destroy &&
      aws_s3_bucket_public_access_block.documents.block_public_policy &&
      aws_s3_bucket_public_access_block.documents.restrict_public_buckets &&
      aws_cloudwatch_log_group.app.retention_in_days == 30
    )
    error_message = "Documents must be private, without versions, and gone after a day. Logs are kept for 30 days."
  }
}

run "refuses_a_short_commit" {
  command = plan
  variables {
    image_tag = "0123456"
  }
  expect_failures = [var.image_tag]
}
