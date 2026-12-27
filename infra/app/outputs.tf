# None of these holds the account ID, because the pipeline's log is public.

output "address" {
  description = "Where the app is"
  value       = "https://${aws_cloudfront_distribution.main.domain_name}"
  sensitive   = true # not in the public log: nobody gets the address before the tests on AWS are done
}

output "cluster" {
  value = aws_ecs_cluster.main.name
}

output "service" {
  value = aws_ecs_service.app.name
}

output "documents_bucket" {
  value = aws_s3_bucket.documents.id
}

output "table" {
  value = aws_dynamodb_table.runs.name
}

output "log_group" {
  value = aws_cloudwatch_log_group.app.name
}
