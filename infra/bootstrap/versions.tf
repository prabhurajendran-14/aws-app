# The first folder. The owner applies it once, with their own rights, before the pipeline can do anything.
#
# There is no backend block, so Terraform keeps the state in this folder on the owner's computer. That is on purpose:
#   - the state bucket does not exist before the first apply
#   - the state holds the email address of the budget alert, and in the bucket the pipeline could read it
# Git ignores the file. If it is lost, everything on AWS keeps working, and only the clean-up is then by hand.

terraform {
  required_version = ">= 1.11" # the first version where locking in S3 is no longer experimental

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }
}

provider "aws" {
  region = local.region

  default_tags {
    tags = { Project = local.name }
  }
}

data "aws_caller_identity" "current" {}

locals {
  name    = "docqa-dev"
  region  = "eu-west-2"
  account = data.aws_caller_identity.current.account_id
}
