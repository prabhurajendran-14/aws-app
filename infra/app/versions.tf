# The app itself. The pipeline applies this folder at every merge to develop. infra/bootstrap must exist first.

terraform {
  required_version = ">= 1.11"

  # The name of the bucket is not here. It comes with: terraform init -backend-config="bucket=NAME"
  backend "s3" {
    key          = "app/terraform.tfstate" # the roles in infra/bootstrap allow only this file
    region       = "eu-west-2"
    encrypt      = true
    use_lockfile = true # two runs cannot change the state at the same time
  }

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
    tags = { Project = local.name } # the pipeline may only change what has this tag
  }
}

data "aws_caller_identity" "current" {}

locals {
  name    = "docqa-dev"
  region  = "eu-west-2"
  account = data.aws_caller_identity.current.account_id
}
