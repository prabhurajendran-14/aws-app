# Compares the roles with docs/plans/aws-hosting.md and the code. No AWS is needed: every answer of AWS is made up.
# Run it in this folder: terraform init -backend=false, then terraform test

mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = { account_id = "000000000000" }
  }
  mock_data "aws_iam_openid_connect_provider" {
    defaults = { arn = "arn:aws:iam::000000000000:oidc-provider/token.actions.githubusercontent.com" }
  }
  mock_data "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::000000000000:role/github-actions-dev" }
  }
  mock_resource "aws_iam_policy" {
    defaults = { arn = "arn:aws:iam::000000000000:policy/made-up" }
  }
  mock_resource "aws_ecr_repository" {
    defaults = { arn = "arn:aws:ecr:eu-west-2:000000000000:repository/docqa-dev" }
  }
}

variables {
  budget_email          = "nobody@example.com"
  github_subject_prefix = "repo:prabhurajendran-14@1/aws-app@2"
}

run "application_role" {
  assert {
    condition = toset(flatten([
      for s in jsondecode(aws_iam_role_policy.app.policy).Statement : s.Action
      ])) == toset([
      "dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:DeleteItem", "dynamodb:Query",
      "dynamodb:ConditionCheckItem", "s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket",
    ])
    error_message = "The application role must have exactly the permissions in the plan."
  }

  assert {
    condition = alltrue([
      for s in jsondecode(aws_iam_role_policy.app.policy).Statement :
      s.Resource == "arn:aws:dynamodb:eu-west-2:000000000000:table/docqa-dev" ||
      (startswith(s.Resource, "arn:aws:s3:::docqa-dev-documents-") &&
      s.Condition.StringEquals["aws:ResourceAccount"] == "000000000000")
    ])
    error_message = "The application role may only use the table and the documents bucket of this account."
  }

  # Each call of the code to DynamoDB and S3, and the permission it needs.
  assert {
    condition = alltrue([
      for call, action in {
        "client.get_item("         = "dynamodb:GetItem"
        "client.update_item("      = "dynamodb:UpdateItem"
        "client.delete_item("      = "dynamodb:DeleteItem"
        "get_paginator(\"query\")" = "dynamodb:Query"
        "client.put_object("       = "s3:PutObject"
        "client.get_object("       = "s3:GetObject"
        "client.delete_object("    = "s3:DeleteObject"
      } :
      strcontains(file("../../backend/src/docqa/review/aws_stores.py"), call) &&
      strcontains(aws_iam_role_policy.app.policy, "\"${action}\"")
    ])
    error_message = "The code in aws_stores.py and the permissions do not match."
  }
}

run "start_up_role" {
  assert {
    condition = toset(flatten([
      for s in jsondecode(aws_iam_role_policy.startup.policy).Statement : s.Resource if s.Action == "ssm:GetParameters"
      ])) == toset([
      for name in ["anthropic-api-key", "access-code", "langfuse-public-key", "langfuse-secret-key"] :
      "arn:aws:ssm:eu-west-2:000000000000:parameter/docqa-dev/${name}"
    ])
    error_message = "The start-up role must read exactly the four secrets."
  }

  assert {
    condition     = !strcontains(aws_iam_role_policy.startup.policy, "dynamodb:") && !strcontains(aws_iam_role_policy.startup.policy, "s3:")
    error_message = "The start-up role must not open documents or results."
  }
}

run "container_roles_are_only_for_ecs" {
  assert {
    condition = alltrue([
      for role in [aws_iam_role.startup, aws_iam_role.app] :
      [for s in jsondecode(role.assume_role_policy).Statement : s.Principal] == [{ Service = "ecs-tasks.amazonaws.com" }]
    ])
    error_message = "Only ECS may use the two roles of the container."
  }
}

run "plan_role" {
  assert {
    condition = jsondecode(aws_iam_role.plan.assume_role_policy).Statement[0].Condition.StringEquals == {
      "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
      "token.actions.githubusercontent.com:sub" = "repo:prabhurajendran-14@1/aws-app@2:pull_request"
    }
    error_message = "Only a pull request of this repository may use the plan role."
  }

  # The last part of the action says what it does. Everything here must only read.
  assert {
    condition = alltrue([
      for action in flatten([
        for policy in [aws_iam_policy.read_settings.policy, aws_iam_role_policy.plan_state.policy] :
        [for s in jsondecode(policy).Statement : s.Action]
      ]) : can(regex("^[a-z0-9]+:(Get|List|Describe)", action))
    ])
    error_message = "The plan role may only read."
  }

  assert {
    condition = alltrue([
      for s in jsondecode(aws_iam_role_policy.plan_state.policy).Statement :
      s.Action != "s3:GetObject" || endswith(s.Resource, "/app/terraform.tfstate")
    ])
    error_message = "The plan role may only open the state of the app."
  }
}

run "neither_pipeline_role_can_read_content" {
  assert {
    condition = length(setintersection(
      toset(flatten([
        for policy in [
          aws_iam_policy.read_settings.policy, aws_iam_policy.deploy_network.policy, aws_iam_policy.deploy_release.policy,
        ] : [for s in jsondecode(policy).Statement : s.Action if !strcontains(jsonencode(s.Resource), "tfstate")]
      ])),
      toset([
        "s3:GetObject", "s3:GetObjectVersion", "s3:PutBucketPolicy", "s3:PutBucketAcl", "s3:PutBucketVersioning",
        "dynamodb:GetItem", "dynamodb:BatchGetItem", "dynamodb:Query", "dynamodb:Scan",
        "ssm:GetParameter", "ssm:GetParameters", "ssm:GetParametersByPath", "ssm:GetParameterHistory",
        "logs:GetLogEvents", "logs:FilterLogEvents",
      ])
    )) == 0
    error_message = "A pipeline role can read a secret, a document or a record, or open the bucket."
  }

  assert {
    condition = !anytrue([
      for policy in [
        aws_iam_policy.read_settings.policy, aws_iam_policy.deploy_network.policy, aws_iam_policy.deploy_release.policy,
      ] : can(regex("\"([a-z0-9]+:)?\\*\"", replace(policy, "/\"Resource\":\"\\*\"/", "")))
    ])
    error_message = "A pipeline role has every action of a service."
  }
}

run "deploy_role_only_hands_over_the_two_roles" {
  assert {
    condition = [
      for s in concat(
        jsondecode(aws_iam_policy.read_settings.policy).Statement,
        jsondecode(aws_iam_policy.deploy_network.policy).Statement,
        jsondecode(aws_iam_policy.deploy_release.policy).Statement,
      ) : s.Action if strcontains(jsonencode(s.Action), "iam:")
    ] == ["iam:PassRole"]
    error_message = "The only iam action of the pipeline is iam:PassRole."
  }

  assert {
    condition = alltrue([
      for s in jsondecode(aws_iam_policy.deploy_release.policy).Statement :
      toset(s.Resource) == toset([aws_iam_role.startup.arn, aws_iam_role.app.arn]) &&
      s.Condition.StringEquals["iam:PassedToService"] == "ecs-tasks.amazonaws.com"
      if s.Action == "iam:PassRole"
    ])
    error_message = "Only the two roles of the container may be handed over, and only to ECS tasks."
  }

  # Without a name or a tag in the way, the pipeline could change things that are not ours.
  assert {
    condition = alltrue([
      for s in concat(
        jsondecode(aws_iam_policy.deploy_network.policy).Statement,
        jsondecode(aws_iam_policy.deploy_release.policy).Statement,
        ) : (
        s.Sid == "RulesOfOurSecurityGroups" || s.Sid == "SignInToTheImageStore" || s.Sid == "TagWhatIsNew" ||
        strcontains(jsonencode(try(s.Condition, {})), "docqa-dev") ||
        alltrue([
          for r in flatten([s.Resource]) :
          strcontains(r, "docqa-dev") || startswith(r, aws_s3_bucket.state.arn) ||
          contains([aws_iam_role.startup.arn, aws_iam_role.app.arn], r)
        ])
      )
    ])
    error_message = "A permission of the deploy role is not limited to docqa-dev."
  }

  # AWS refuses a longer policy, and we would only find out when applying it.
  assert {
    condition = alltrue([
      for policy in [
        aws_iam_policy.read_settings.policy, aws_iam_policy.deploy_network.policy, aws_iam_policy.deploy_release.policy,
      ] : length(policy) <= 6144
    ])
    error_message = "A policy is longer than the 6144 characters that AWS allows."
  }
}

run "stores" {
  assert {
    condition = (
      aws_ecr_repository.app.name == "docqa-dev" && aws_ecr_repository.app.image_tag_mutability == "IMMUTABLE" &&
      aws_ecr_repository.app.image_scanning_configuration[0].scan_on_push &&
      jsondecode(aws_ecr_lifecycle_policy.app.policy).rules[0].selection.countNumber == 10
    )
    error_message = "The image store must be docqa-dev, with fixed tags, a scan and the last 10 images."
  }

  assert {
    condition     = !aws_s3_bucket.state.force_destroy && !aws_ecr_repository.app.force_delete
    error_message = "The state and the images must not be easy to delete by accident."
  }

  assert {
    condition     = aws_s3_bucket_versioning.state.versioning_configuration[0].status == "Enabled"
    error_message = "The state bucket must keep earlier versions."
  }
}

run "refuses_another_repository" {
  command = plan
  variables {
    github_subject_prefix = "repo:somebody-else@1/aws-app@2"
  }
  expect_failures = [var.github_subject_prefix]
}
