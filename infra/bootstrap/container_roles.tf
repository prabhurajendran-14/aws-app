# The two roles of the container. The pipeline may hand them to ECS, but cannot change them.

locals {
  # Made by the owner by hand. Terraform never sees the values.
  secrets = ["anthropic-api-key", "access-code", "langfuse-public-key", "langfuse-secret-key"]

  table = "arn:aws:dynamodb:${local.region}:${local.account}:table/${local.name}"
  logs  = "arn:aws:logs:${local.region}:${local.account}:log-group:${local.name}"

  # infra/app makes this bucket later, and AWS picks the end of its name. Every permission for it also asks that the
  # bucket is in this account, because somebody else could make one with the same beginning.
  documents    = "arn:aws:s3:::${local.name}-documents-*"
  this_account = { StringEquals = { "aws:ResourceAccount" = local.account } }
}

# --- Start-up: ECS uses it to start the container ----------------------------------------------

resource "aws_iam_role" "startup" {
  name        = "${local.name}-startup"
  description = "ECS pulls the image, reads the secrets and writes logs"

  # AWS's guide shows no condition for the account here, as it does for the role below. Handing a role to ECS needs
  # iam:PassRole, which only works inside one account.
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ecs-tasks.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "startup" {
  name = "startup"
  role = aws_iam_role.startup.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "SignInToTheImageStore"
        Effect   = "Allow"
        Action   = "ecr:GetAuthorizationToken"
        Resource = "*" # AWS allows no narrower resource here
      },
      {
        Sid      = "PullTheImage"
        Effect   = "Allow"
        Action   = ["ecr:BatchCheckLayerAvailability", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
        Resource = aws_ecr_repository.app.arn
      },
      {
        # The parameters use AWS's own key for Parameter Store, which needs no extra permission.
        Sid    = "ReadTheSecrets"
        Effect = "Allow"
        Action = "ssm:GetParameters"
        Resource = [
          for secret in local.secrets : "arn:aws:ssm:${local.region}:${local.account}:parameter/${local.name}/${secret}"
        ]
      },
      {
        Sid      = "WriteLogs"
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${local.logs}:log-stream:*"
      },
    ]
  })
}

# --- Application: the code in the container uses it --------------------------------------------

resource "aws_iam_role" "app" {
  name        = "${local.name}-app"
  description = "The application uses the files in the documents bucket and the records in the table"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ecs-tasks.amazonaws.com" }
      Action    = "sts:AssumeRole"
      Condition = {
        StringEquals = { "aws:SourceAccount" = local.account }
        ArnLike      = { "aws:SourceArn" = "arn:aws:ecs:${local.region}:${local.account}:*" }
      }
    }]
  })
}

resource "aws_iam_role_policy" "app" {
  name = "app"
  role = aws_iam_role.app.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        # No Scan: the app always asks for one run, and never lists the whole table.
        Sid    = "UseRecords"
        Effect = "Allow"
        Action = [
          "dynamodb:ConditionCheckItem", "dynamodb:DeleteItem", "dynamodb:GetItem", "dynamodb:PutItem",
          "dynamodb:Query", "dynamodb:UpdateItem",
        ]
        Resource = local.table
      },
      {
        Sid       = "UseFiles"
        Effect    = "Allow"
        Action    = ["s3:DeleteObject", "s3:GetObject", "s3:PutObject"]
        Resource  = "${local.documents}/*"
        Condition = local.this_account
      },
      {
        # Without it S3 answers "forbidden" for a file that is gone, and the app could not tell the difference.
        Sid       = "SeeWhetherAFileExists"
        Effect    = "Allow"
        Action    = "s3:ListBucket"
        Resource  = local.documents
        Condition = local.this_account
      },
    ]
  })
}

# --- Roles of the AWS services themselves -----------------------------------------------------

# AWS makes these by itself at the first use, but only for someone who may create roles. The pipeline may not.
resource "aws_iam_service_linked_role" "needed" {
  for_each         = var.service_linked_roles
  aws_service_name = each.value
}
