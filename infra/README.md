# Ephemeral deployment to Amazon Bedrock AgentCore

The demo never stays deployed. The lifecycle is: deploy, invoke, capture evidence, destroy. Two IaC paths are provided; both end in full teardown.

## Path A: Terraform (recommended for the full story)

Everything in `terraform/`. Uses the native `aws_bedrockagentcore_agent_runtime` resource (hashicorp/aws >= 6.32) with the S3 code_configuration mode: no Docker, no ECR. The packaging script cross-installs dependencies for ARM64 (AgentCore runs on Graviton) and Terraform uploads the ZIP.

```bash
cd infra/terraform
terraform init
terraform plan
terraform apply     # packages code, uploads to S3, creates IAM role + runtime

# invoke (payload: {"document": "...", "mode": "offline" | "agentic"})
aws bedrock-agentcore invoke-agent-runtime \
  --agent-runtime-arn "$(terraform output -raw agent_runtime_arn)" \
  --payload '{"document": "...", "mode": "offline"}' \
  --region us-east-1 out.json

terraform destroy   # removes runtime, role, bucket (force_destroy), everything
```

Design notes:

- The source hash is injected as the `_CODE_VERSION` environment variable. AgentCore caches the ZIP at creation; a config change is what forces a re-fetch, so code changes automatically roll the runtime.
- The artifact bucket has `force_destroy = true`: `terraform destroy` leaves nothing behind.
- Dependencies are installed with `--only-binary=:all:` targeting `aarch64-manylinux2014`. Skipping this produces silent import errors on Graviton.

## Path B: AgentCore CLI (fastest inner loop)

AWS recommends the AgentCore CLI for new projects (the Python starter toolkit is legacy).

```bash
npm install -g @aws/agentcore-cli
cdk bootstrap aws://ACCOUNT/REGION   # once
agentcore init                        # point it at src/regulated_agents/app.py
agentcore dev                         # local test loop
agentcore deploy                      # ~3 minutes first time
agentcore destroy
```

## Prerequisites (both paths)

- AWS account (Free Tier works; the free plan auto-closes after 6 months)
- Claude model access enabled in the Bedrock console
- Path A: Terraform >= 1.5; Path B: Node.js 20+

## Evidence to capture before destroying

- Terminal recording or GIF of an end-to-end invocation
- The structured audit trail (JSON events) from a run
- Eval results JSON committed to evals/results/

Cost note: AgentCore Runtime bills active vCPU/GB time only; I/O wait on model
responses is free. A full deploy-eval-destroy cycle costs cents.
