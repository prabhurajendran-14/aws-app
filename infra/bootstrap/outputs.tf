# For the GitHub secrets. The addresses of the roles hold the account ID, so do not copy them anywhere public.

output "state_bucket" {
  description = "GitHub secret TF_STATE_BUCKET"
  value       = aws_s3_bucket.state.id
}

output "plan_role" {
  description = "GitHub secret AWS_PLAN_ROLE_ARN"
  value       = aws_iam_role.plan.arn
}

output "deploy_role" {
  description = "GitHub secret AWS_ROLE_ARN, in the environment development"
  value       = data.aws_iam_role.deploy.arn
}
