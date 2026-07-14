variable "region" {
  description = "AWS region (must support Bedrock AgentCore)"
  type        = string
  default     = "us-east-1"
}

variable "name" {
  description = "Base name for all resources"
  type        = string
  default     = "regulated-multiagent-ref"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,40}$", var.name))
    error_message = "Name must be lowercase alphanumeric with hyphens, 3-41 chars."
  }
}

variable "python_runtime" {
  description = "AgentCore code runtime version"
  type        = string
  default     = "PYTHON_3_12"
}

variable "bedrock_model_id" {
  description = "Optional Bedrock model ID override passed to the agent as BEDROCK_MODEL_ID"
  type        = string
  default     = ""
}
