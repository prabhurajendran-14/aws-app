# What the pipeline may do. Two roles use it:
#   github-actions-dev  releases, only from develop. Made by hand (decision 0001). Here it only gets its permissions.
#   docqa-dev-plan      shows on a pull request what would change. It can change nothing.
#
# Neither has any iam permission, except that the first may hand the two container roles to ECS.
#
# Where a name or an ARN cannot tell our resources from others, the tag Project does. Both folders set it on
# everything. A comment says where AWS offers neither.

locals {
  ec2        = "arn:aws:ec2:${local.region}:${local.account}"
  elb        = "arn:aws:elasticloadbalancing:${local.region}:${local.account}"
  ecs        = "arn:aws:ecs:${local.region}:${local.account}"
  cloudfront = "arn:aws:cloudfront::${local.account}"

  tagged_new = { StringEquals = { "aws:RequestTag/Project" = local.name } }  # what is being made gets our tag
  tagged_own = { StringEquals = { "aws:ResourceTag/Project" = local.name } } # what exists has our tag

  state_file = "${aws_s3_bucket.state.arn}/app/terraform.tfstate" # the key is in infra/app/versions.tf
}

# --- Reading settings: both roles --------------------------------------------------------------

resource "aws_iam_policy" "read_settings" {
  name        = "${local.name}-read-settings"
  description = "Read how the resources are set up. No secret, document or record"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        # AWS allows no narrower resource for any of these. They show settings of the whole account in this region,
        # never the content of anything.
        Sid    = "ListsThatCannotBeNarrowed"
        Effect = "Allow"
        Action = [
          "cloudfront:ListCachePolicies",
          "cloudfront:ListOriginRequestPolicies",
          "ec2:DescribeAccountAttributes",
          "ec2:DescribeInternetGateways",
          "ec2:DescribeManagedPrefixLists",
          "ec2:DescribeNetworkAcls",
          "ec2:DescribeNetworkInterfaces",
          "ec2:DescribeRouteTables",
          "ec2:DescribeSecurityGroupRules",
          "ec2:DescribeSecurityGroups",
          "ec2:DescribeSubnets",
          "ec2:DescribeVpcs",
          "ecs:DescribeTaskDefinition", # of any task definition, also the plain settings in it
          "elasticloadbalancing:Describe*",
          "logs:DescribeLogGroups",
        ]
        Resource  = "*"
        Condition = { StringEquals = { "aws:RequestedRegion" = [local.region, "us-east-1"] } } # CloudFront is there
      },
      {
        Sid      = "Network"
        Effect   = "Allow"
        Action   = ["ec2:DescribeVpcAttribute", "ec2:GetManagedPrefixListEntries"]
        Resource = ["${local.ec2}:vpc/*", "arn:aws:ec2:${local.region}:aws:prefix-list/*"]
      },
      {
        # The ID of a distribution is not known before it exists, so this is every distribution of the account.
        Sid    = "CloudFront"
        Effect = "Allow"
        Action = [
          "cloudfront:GetCachePolicy",
          "cloudfront:GetDistribution",
          "cloudfront:GetOriginRequestPolicy",
          "cloudfront:GetVpcOrigin",
          "cloudfront:ListTagsForResource",
        ]
        Resource = [
          "${local.cloudfront}:cache-policy/*",
          "${local.cloudfront}:distribution/*",
          "${local.cloudfront}:origin-request-policy/*",
          "${local.cloudfront}:vpcorigin/*",
        ]
      },
      {
        Sid    = "Container"
        Effect = "Allow"
        Action = [
          "ecs:DescribeClusters",
          "ecs:DescribeServiceDeployments",
          "ecs:DescribeServiceRevisions",
          "ecs:DescribeServices",
          "ecs:ListServiceDeployments",
          "ecs:ListTagsForResource",
        ]
        Resource = [
          "${local.ecs}:cluster/${local.name}",
          "${local.ecs}:service/${local.name}/${local.name}",
          "${local.ecs}:service-deployment/${local.name}/${local.name}/*",
          "${local.ecs}:service-revision/${local.name}/${local.name}/*",
          "${local.ecs}:task-definition/${local.name}:*",
        ]
      },
      {
        Sid    = "Table"
        Effect = "Allow"
        Action = [
          "dynamodb:DescribeContinuousBackups",
          "dynamodb:DescribeTable",
          "dynamodb:DescribeTimeToLive",
          "dynamodb:ListTagsOfResource",
        ]
        Resource = local.table
      },
      {
        Sid      = "Logs"
        Effect   = "Allow"
        Action   = "logs:ListTagsForResource"
        Resource = [local.logs, "${local.logs}:*"]
      },
      {
        # Terraform asks whether the bucket exists, and AWS has only ListBucket for that. It also shows the names of
        # the files, which are run IDs, but not what is in them.
        Sid    = "DocumentsBucket"
        Effect = "Allow"
        Action = [
          "s3:GetAccelerateConfiguration",
          "s3:GetBucket*",
          "s3:GetEncryptionConfiguration",
          "s3:GetLifecycleConfiguration",
          "s3:GetReplicationConfiguration",
          "s3:ListBucket",
          "s3:ListTagsForResource",
        ]
        Resource  = local.documents
        Condition = local.this_account
      },
    ]
  })
}

# --- Plan: pull requests -----------------------------------------------------------------------

data "aws_iam_openid_connect_provider" "github" {
  url = "https://token.actions.githubusercontent.com" # made by hand, like github-actions-dev
}

resource "aws_iam_role" "plan" {
  name        = "${local.name}-plan"
  description = "Pull requests: show what Terraform would change"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = data.aws_iam_openid_connect_provider.github.arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "${var.github_subject_prefix}:pull_request"
        }
      }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "plan_read_settings" {
  role       = aws_iam_role.plan.name
  policy_arn = aws_iam_policy.read_settings.arn
}

resource "aws_iam_role_policy" "plan_state" {
  name = "read-state"
  role = aws_iam_role.plan.id

  # It cannot write, so it cannot take the lock either: terraform plan needs -lock=false.
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Sid = "FindTheState", Effect = "Allow", Action = "s3:ListBucket", Resource = aws_s3_bucket.state.arn },
      { Sid = "ReadTheState", Effect = "Allow", Action = "s3:GetObject", Resource = local.state_file },
    ]
  })
}

# --- Deploy: releases --------------------------------------------------------------------------

data "aws_iam_role" "deploy" {
  name = "github-actions-dev"
}

resource "aws_iam_role_policy_attachment" "deploy" {
  for_each = {
    read_settings = aws_iam_policy.read_settings.arn
    network       = aws_iam_policy.deploy_network.arn
    release       = aws_iam_policy.deploy_release.arn
  }
  role       = data.aws_iam_role.deploy.name
  policy_arn = each.value
}

resource "aws_iam_policy" "deploy_network" {
  name        = "${local.name}-deploy-network"
  description = "Create and change the network, the load balancer and CloudFront"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "MakeTheNetwork"
        Effect    = "Allow"
        Action    = "ec2:CreateVpc"
        Resource  = "${local.ec2}:vpc/*"
        Condition = local.tagged_new
      },
      {
        Sid    = "MakePartsOfTheNetwork"
        Effect = "Allow"
        Action = [
          "ec2:CreateInternetGateway", "ec2:CreateRouteTable", "ec2:CreateSecurityGroup", "ec2:CreateSubnet",
        ]
        Resource = [
          "${local.ec2}:internet-gateway/*", "${local.ec2}:route-table/*",
          "${local.ec2}:security-group/*", "${local.ec2}:subnet/*",
        ]
        Condition = local.tagged_new
      },
      {
        Sid       = "OnlyInOurNetwork"
        Effect    = "Allow"
        Action    = ["ec2:CreateRouteTable", "ec2:CreateSecurityGroup", "ec2:CreateSubnet"]
        Resource  = "${local.ec2}:vpc/*"
        Condition = local.tagged_own
      },
      {
        Sid    = "ChangeOurNetwork"
        Effect = "Allow"
        Action = [
          "ec2:AssociateRouteTable",
          "ec2:AttachInternetGateway",
          "ec2:AuthorizeSecurityGroupEgress",
          "ec2:AuthorizeSecurityGroupIngress",
          "ec2:CreateRoute",
          "ec2:DeleteInternetGateway",
          "ec2:DeleteRoute",
          "ec2:DeleteRouteTable",
          "ec2:DeleteSecurityGroup",
          "ec2:DeleteSubnet",
          "ec2:DeleteTags",
          "ec2:DeleteVpc",
          "ec2:DetachInternetGateway",
          "ec2:DisassociateRouteTable",
          "ec2:ModifySecurityGroupRules",
          "ec2:ReplaceRoute",
          "ec2:ReplaceRouteTableAssociation",
          "ec2:RevokeSecurityGroupEgress",
          "ec2:RevokeSecurityGroupIngress",
        ]
        Resource  = "${local.ec2}:*/*"
        Condition = local.tagged_own
      },
      {
        # AWS also asks about the rule itself and the list of CloudFront's addresses in it. Neither can have our tag at
        # that moment. The security group must have it, as the statement above says, so this alone allows nothing.
        Sid    = "RulesOfOurSecurityGroups"
        Effect = "Allow"
        Action = [
          "ec2:AuthorizeSecurityGroupEgress", "ec2:AuthorizeSecurityGroupIngress", "ec2:ModifySecurityGroupRules",
        ]
        Resource = ["${local.ec2}:security-group-rule/*", "arn:aws:ec2:${local.region}:aws:prefix-list/*"]
      },
      {
        # Only while making something. Otherwise the pipeline could put our tag on a network that is not ours.
        Sid      = "TagWhatIsNew"
        Effect   = "Allow"
        Action   = "ec2:CreateTags"
        Resource = "${local.ec2}:*/*"
        Condition = {
          StringEquals = {
            "ec2:CreateAction" = [
              "AuthorizeSecurityGroupEgress", "AuthorizeSecurityGroupIngress", "CreateInternetGateway",
              "CreateRouteTable", "CreateSecurityGroup", "CreateSubnet", "CreateVpc",
            ]
          }
        }
      },
      {
        Sid       = "ChangeOurTags"
        Effect    = "Allow"
        Action    = "ec2:CreateTags"
        Resource  = "${local.ec2}:*/*"
        Condition = local.tagged_own
      },
      {
        Sid    = "LoadBalancer"
        Effect = "Allow"
        Action = [
          "elasticloadbalancing:AddTags",
          "elasticloadbalancing:CreateListener",
          "elasticloadbalancing:CreateLoadBalancer",
          "elasticloadbalancing:CreateTargetGroup",
          "elasticloadbalancing:DeleteListener",
          "elasticloadbalancing:DeleteLoadBalancer",
          "elasticloadbalancing:DeleteTargetGroup",
          "elasticloadbalancing:ModifyListener",
          "elasticloadbalancing:ModifyListenerAttributes",
          "elasticloadbalancing:ModifyLoadBalancerAttributes",
          "elasticloadbalancing:ModifyTargetGroup",
          "elasticloadbalancing:ModifyTargetGroupAttributes",
          "elasticloadbalancing:RemoveTags",
          "elasticloadbalancing:SetSecurityGroups",
          "elasticloadbalancing:SetSubnets",
        ]
        Resource = [
          "${local.elb}:listener/app/${local.name}/*",
          "${local.elb}:loadbalancer/app/${local.name}/*",
          "${local.elb}:targetgroup/${local.name}/*",
        ]
      },
      {
        # AWS allows no narrower resource for making one, so the tag has to do.
        Sid       = "MakeCloudFront"
        Effect    = "Allow"
        Action    = ["cloudfront:CreateDistribution", "cloudfront:CreateVpcOrigin"]
        Resource  = "*"
        Condition = local.tagged_new
      },
      {
        # CloudFront cannot limit this to new ones, as EC2 can above. So the pipeline could put our tag on another
        # distribution of this account and then change it.
        Sid       = "TagCloudFront"
        Effect    = "Allow"
        Action    = "cloudfront:TagResource"
        Resource  = ["${local.cloudfront}:distribution/*", "${local.cloudfront}:vpcorigin/*"]
        Condition = local.tagged_new
      },
      {
        Sid    = "ChangeOurCloudFront"
        Effect = "Allow"
        Action = [
          "cloudfront:DeleteDistribution",
          "cloudfront:DeleteVpcOrigin",
          "cloudfront:UntagResource",
          "cloudfront:UpdateDistribution",
          "cloudfront:UpdateVpcOrigin",
        ]
        Resource  = ["${local.cloudfront}:distribution/*", "${local.cloudfront}:vpcorigin/*"]
        Condition = local.tagged_own
      },
    ]
  })
}

resource "aws_iam_policy" "deploy_release" {
  name        = "${local.name}-deploy-release"
  description = "Push the image, keep the state, and create and change the container, the bucket, the table and the logs"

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
        # Reading is for a second try of the same commit: its tag exists already and cannot be overwritten.
        Sid    = "PushTheImage"
        Effect = "Allow"
        Action = [
          "ecr:BatchCheckLayerAvailability",
          "ecr:BatchGetImage",
          "ecr:CompleteLayerUpload",
          "ecr:DescribeImages",
          "ecr:GetDownloadUrlForLayer",
          "ecr:InitiateLayerUpload",
          "ecr:PutImage",
          "ecr:UploadLayerPart",
        ]
        Resource = aws_ecr_repository.app.arn
      },
      { Sid = "FindTheState", Effect = "Allow", Action = "s3:ListBucket", Resource = aws_s3_bucket.state.arn },
      {
        Sid      = "KeepTheState"
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject"]
        Resource = [local.state_file, "${local.state_file}.tflock"]
      },
      { Sid = "Unlock", Effect = "Allow", Action = "s3:DeleteObject", Resource = "${local.state_file}.tflock" },
      {
        Sid    = "Container"
        Effect = "Allow"
        Action = [
          "ecs:CreateCluster",
          "ecs:CreateService",
          "ecs:DeleteCluster",
          "ecs:DeleteService",
          "ecs:RegisterTaskDefinition",
          "ecs:TagResource",
          "ecs:UntagResource",
          "ecs:UpdateCluster",
          "ecs:UpdateService",
        ]
        Resource = [
          "${local.ecs}:cluster/${local.name}",
          "${local.ecs}:service/${local.name}/${local.name}",
          "${local.ecs}:task-definition/${local.name}:*",
        ]
      },
      {
        # Whoever chooses the image can read what the container can read. That is why only develop may release.
        Sid       = "HandTheTwoRolesToEcs"
        Effect    = "Allow"
        Action    = "iam:PassRole"
        Resource  = [aws_iam_role.startup.arn, aws_iam_role.app.arn]
        Condition = { StringEquals = { "iam:PassedToService" = "ecs-tasks.amazonaws.com" } }
      },
      {
        # A bucket that is only being made may have no account to ask for yet. It is always made in our own.
        Sid      = "MakeTheDocumentsBucket"
        Effect   = "Allow"
        Action   = ["s3:CreateBucket", "s3:TagResource"]
        Resource = local.documents
      },
      {
        # Not here on purpose: opening the bucket with a policy or ACL, turning on versions, and deleting it.
        Sid    = "ChangeTheDocumentsBucket"
        Effect = "Allow"
        Action = [
          "s3:PutBucketPublicAccessBlock",
          "s3:PutBucketTagging",
          "s3:PutEncryptionConfiguration",
          "s3:PutLifecycleConfiguration",
          "s3:UntagResource",
        ]
        Resource  = local.documents
        Condition = local.this_account
      },
      {
        # Deleting the table is not here on purpose. A change that would replace it then fails.
        Sid    = "Table"
        Effect = "Allow"
        Action = [
          "dynamodb:CreateTable",
          "dynamodb:TagResource",
          "dynamodb:UntagResource",
          "dynamodb:UpdateTable",
          "dynamodb:UpdateTimeToLive",
        ]
        Resource = local.table
      },
      {
        Sid      = "Logs"
        Effect   = "Allow"
        Action   = ["logs:CreateLogGroup", "logs:PutRetentionPolicy", "logs:TagResource", "logs:UntagResource"]
        Resource = [local.logs, "${local.logs}:*"]
      },
    ]
  })
}
