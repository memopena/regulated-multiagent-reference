# Ephemeral AgentCore deployment: terraform apply -> run evals -> terraform destroy.
# Uses the S3 code_configuration path (no Docker, no ECR): the packaging script
# builds an ARM64-compatible ZIP and Terraform uploads it.

data "aws_caller_identity" "current" {}

locals {
  # Hash of the agent source; when code changes, the artifact and the
  # _CODE_VERSION env var change, forcing AgentCore to re-fetch the ZIP.
  source_hash = sha256(join("", [
    for f in fileset("${path.module}/../../src", "**/*.{py,yaml}") :
    filesha256("${path.module}/../../src/${f}")
  ]))

  artifact_key = "agent-${local.source_hash}.zip"
  # AgentCore runtime names must be alphanumeric/underscore.
  runtime_name = replace(var.name, "-", "_")
}

# --- Artifact bucket (force_destroy: nothing survives terraform destroy) ---

resource "aws_s3_bucket" "artifacts" {
  bucket        = "${var.name}-artifacts-${data.aws_caller_identity.current.account_id}"
  force_destroy = true
}

resource "null_resource" "package" {
  triggers = {
    source_hash = local.source_hash
    script_hash = filesha256("${path.module}/../scripts/package.sh")
  }

  provisioner "local-exec" {
    command     = "bash infra/scripts/package.sh ${local.source_hash}"
    working_dir = "${path.module}/../.."
  }
}

resource "aws_s3_object" "agent_zip" {
  bucket = aws_s3_bucket.artifacts.id
  key    = local.artifact_key
  source = "${path.module}/../../dist/agent.zip"

  depends_on = [null_resource.package]
}

# --- IAM role the runtime assumes ---

data "aws_iam_policy_document" "assume_role" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["bedrock-agentcore.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "runtime_permissions" {
  statement {
    sid    = "InvokeBedrockModels"
    effect = "Allow"
    actions = [
      "bedrock:InvokeModel",
      "bedrock:InvokeModelWithResponseStream",
    ]
    resources = ["*"]
  }

  statement {
    sid       = "FetchCodeArtifact"
    effect    = "Allow"
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.artifacts.arn}/*"]
  }

  statement {
    sid    = "WriteLogs"
    effect = "Allow"
    actions = [
      "logs:CreateLogGroup",
      "logs:CreateLogStream",
      "logs:PutLogEvents",
    ]
    resources = ["arn:aws:logs:${var.region}:${data.aws_caller_identity.current.account_id}:*"]
  }
}

resource "aws_iam_role" "runtime" {
  name               = "${var.name}-runtime-role"
  assume_role_policy = data.aws_iam_policy_document.assume_role.json
}

resource "aws_iam_role_policy" "runtime" {
  name   = "${var.name}-runtime-policy"
  role   = aws_iam_role.runtime.id
  policy = data.aws_iam_policy_document.runtime_permissions.json
}

# --- The AgentCore runtime ---

resource "aws_bedrockagentcore_agent_runtime" "compliance_review" {
  agent_runtime_name = local.runtime_name
  description        = "Multi-agent compliance document review (reference implementation)"
  role_arn           = aws_iam_role.runtime.arn

  agent_runtime_artifact {
    code_configuration {
      entry_point = ["agent_main.py"]
      runtime     = var.python_runtime
      code {
        s3 {
          bucket = aws_s3_bucket.artifacts.id
          prefix = aws_s3_object.agent_zip.key
        }
      }
    }
  }

  network_configuration {
    network_mode = "PUBLIC"
  }

  environment_variables = merge(
    {
      # Code-change detection: new hash forces AgentCore to reload the artifact
      _CODE_VERSION  = local.source_hash
      MODEL_PROVIDER = "bedrock"
    },
    var.bedrock_model_id != "" ? { BEDROCK_MODEL_ID = var.bedrock_model_id } : {}
  )
}
