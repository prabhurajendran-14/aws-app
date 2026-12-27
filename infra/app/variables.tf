variable "image_tag" {
  description = "Which image to run: the full Git commit"
  type        = string

  validation {
    condition     = can(regex("^[0-9a-f]{40}$", var.image_tag))
    error_message = "It must be a full Git commit: 40 characters, 0-9 and a-f."
  }
}

variable "langfuse_base_url" {
  description = "Where Langfuse is. The address belongs to the region of the Langfuse account"
  type        = string
  default     = "https://cloud.langfuse.com"

  validation {
    condition     = startswith(var.langfuse_base_url, "https://")
    error_message = "It must begin with https://."
  }
}
