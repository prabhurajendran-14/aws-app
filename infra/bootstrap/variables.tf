variable "budget_email" {
  description = "Who gets an email when the month's AWS cost passes the limit. Type it in, never save it in Git."
  type        = string
  sensitive   = true

  validation {
    condition     = can(regex("^[^@ ]+@[^@ ]+$", var.budget_email))
    error_message = "This is not an email address."
  }
}

variable "github_subject_prefix" {
  description = <<-EOT
    How GitHub names this repository in its tokens, for example repo:prabhurajendran-14@123/aws-app@456.
    Repositories made after 15 July 2026 have the numbers, older ones do not. The deployment guide has the command
    that shows it.
  EOT
  type        = string

  validation {
    condition     = can(regex("^repo:prabhurajendran-14(@[0-9]+/aws-app@[0-9]+|/aws-app)$", var.github_subject_prefix))
    error_message = "It must be repo:prabhurajendran-14@NUMBER/aws-app@NUMBER, or repo:prabhurajendran-14/aws-app."
  }
}

variable "service_linked_roles" {
  description = "Roles that AWS services need for themselves. Leave out those that the account already has."
  type        = set(string)
  default = [
    "ecs.amazonaws.com",
    "elasticloadbalancing.amazonaws.com",
    "vpcorigin.cloudfront.amazonaws.com",
  ]
}

variable "allow_removal" {
  description = "Only for removing everything after the demo: lets Terraform delete the images and the app's state."
  type        = bool
  default     = false
}
