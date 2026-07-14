output "agent_runtime_arn" {
  description = "ARN of the deployed AgentCore runtime"
  value       = aws_bedrockagentcore_agent_runtime.compliance_review.agent_runtime_arn
}

output "agent_runtime_id" {
  description = "ID of the deployed AgentCore runtime (use with aws bedrock-agentcore invoke-agent-runtime)"
  value       = aws_bedrockagentcore_agent_runtime.compliance_review.agent_runtime_id
}

output "agent_runtime_version" {
  description = "Version of the deployed AgentCore runtime"
  value       = aws_bedrockagentcore_agent_runtime.compliance_review.agent_runtime_version
}

output "artifact_bucket" {
  description = "S3 bucket holding the code artifact (destroyed with the stack)"
  value       = aws_s3_bucket.artifacts.id
}
