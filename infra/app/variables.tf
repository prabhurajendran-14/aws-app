variable "image_tag" {
  description = "Which image to run: the full Git commit"
  type        = string

  validation {
    condition     = can(regex("^[0-9a-f]{40}$", var.image_tag))
    error_message = "It must be a full Git commit: 40 characters, 0-9 and a-f."
  }
}
