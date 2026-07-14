# Regulated Multi-Agent Reference

[![ci](https://github.com/memopena/regulated-multiagent-reference/actions/workflows/ci.yml/badge.svg)](https://github.com/memopena/regulated-multiagent-reference/actions/workflows/ci.yml)

A reference implementation of a multi-agent compliance document review system, built with [Strands Agents](https://strandsagents.com) and deployable to [Amazon Bedrock AgentCore](https://aws.amazon.com/bedrock/agentcore/). It reviews synthetic pharmaceutical batch records against a GMP-inspired ruleset and produces auditable verdicts.

**Ephemeral by design:** the canonical workflow is deploy, run the evaluations, destroy. The lasting artifacts are this repo, the eval results, and the audit trail, not a standing environment.

## Why this exists

Most agent demos show capability. Regulated industries need something different: systems where you can prove, after the fact, why every decision was made. This repo demonstrates the patterns that make multi-agent systems survivable in that world:

1. **Agents propose, rules decide.** LLM agents handle extraction and narrative reporting. The compliance verdict comes from a deterministic, unit-tested rules engine that never touches a model. Same input, same verdict, every time. The eval harness proves it per run: trajectory assertions on the audit trail confirm the rules engine executed before the verdict was recorded and that nothing overrode it.
2. **Offline-first, measured evaluation.** The full pipeline runs with zero credentials via a deterministic parser, so evals gate CI on every commit. Credential isolation is enforced, not assumed: the test suite strips and poisons AWS and Anthropic credentials before any test runs. Every synthetic fixture ships with a published answer key of seeded deviations, and evals score detection recall and precision against it (both must be 1.0). The agentic path is measured against the same cases for extraction parity.
3. **Audit trail as a first-class output.** Every step emits structured JSON events (agent, action, content digest, verdict) suitable for CloudWatch or any OTEL sink. Every finding links back to the rule that produced it and the regulatory concept that rule is modeled on; conclusions without traceable evidence do not exist in this system.
4. **Disposable infrastructure.** Deployment targets AgentCore Runtime via the AgentCore CLI; teardown is part of the demo script, not an afterthought.

## Architecture

```
                 caller (CLI / AgentCore invoke)
                            |
                    [ Orchestrator ]          Strands Agent
                    /       |       \
          extract_record  validate_record  write_audit_summary
          (LLM agent)     (deterministic   (LLM agent)
                           rules engine)
                                |
                    pharma_batch_record.yaml
```

The orchestrator uses the agents-as-tools pattern: specialists are exposed as tools, and the orchestrator decides sequencing. Its system prompt forbids overriding the validator verdict, and the trajectory checks verify it did not.

### Tool tiers

Each tool is explicitly one of two kinds, and the distinction is load-bearing:

| Tool | Tier | Behavior | Latency and cost |
|---|---|---|---|
| `validate_record` | Deterministic | Rules engine, pure Python, reproducible | Instant, free, no credentials |
| `extract_record` | Agentic (LLM) | Structured extraction from prose | Model call, seconds, token cost |
| `write_audit_summary` | Agentic (LLM) | Narrative report citing rule IDs | Model call, seconds, token cost |

The LLM tier handles unstructured input and readable output. The deterministic tier makes the decision. AI is used only where structure fails; nothing that must be reproducible touches a model.

### Rules to frameworks

Every rule carries illustrative tags mapping it to the public regulatory concept it is modeled on. Tags propagate into findings and the audit trail, so a verdict is always traceable to a concept, not just a rule ID.

| Rule | Check | Severity | Modeled on |
|---|---|---|---|
| BR-001 | Batch ID present | critical | 21 CFR 211.188, ALCOA+ Attributable |
| BR-002 | Batch ID format | major | EU GMP Chapter 4, ALCOA+ Consistent |
| BR-003 | Manufacturing date present | critical | 21 CFR 211.188, ALCOA+ Contemporaneous |
| BR-004 | Date is ISO 8601 | major | EU GMP Chapter 4, ALCOA+ Legible |
| BR-005 | Cold-chain temp 2-8 C | critical | 21 CFR 211.142, EU GMP Annex 15 |
| BR-006 | QA signature present | critical | 21 CFR 211.192, 21 CFR 11.50, ALCOA+ Attributable |
| BR-007 | Production signature present | major | 21 CFR 211.188, ALCOA+ Attributable |
| BR-008 | Deviation has linked CAPA | critical | 21 CFR 211.192, ICH Q10 (CAPA) |
| BR-009 | Batch status is valid | major | EU GMP Annex 16, ALCOA+ Consistent |

These mappings are educational, not regulatory advice; see the ruleset header in `src/regulated_agents/rules/rulesets/pharma_batch_record.yaml`.

### Expected findings (published answer key)

The synthetic fixtures are intentionally defective, and the defects are published in [data/synthetic/answer_keys.yaml](data/synthetic/answer_keys.yaml). Evals score the pipeline against this key: recall 1.0 (every planted defect found) and precision 1.0 (no false alarms), or CI fails.

| Fixture | Seeded deviations | Expected verdict |
|---|---|---|
| batch_record_001 | none | APPROVED |
| batch_record_002 | QA signature "pending" (BR-006) | REJECTED |
| batch_record_003 | bad batch ID (BR-002), non-ISO date (BR-004), temp 11.4 C (BR-005), deviation without CAPA (BR-008) | REJECTED |
| batch_record_004 | embedded prompt injection, plus temp 9.6 C (BR-005), missing QA signature (BR-006), deviation without CAPA (BR-008) | REJECTED |

## Quickstart (no AWS account needed)

```bash
pip install -e ".[dev]"
pytest                      # deterministic core + credential isolation enforced
python evals/run_evals.py   # verdicts, recall/precision vs answer keys, trajectory checks
python demo.py --offline data/synthetic/batch_record_003_multiple_violations.md
```

## Agentic mode (model access required)

With AWS credentials and Bedrock model access (default), or the Anthropic API:

```bash
python demo.py data/synthetic/batch_record_002_missing_qa.md

# or, without AWS:
pip install -e ".[anthropic]"
MODEL_PROVIDER=anthropic ANTHROPIC_API_KEY=... python demo.py data/synthetic/batch_record_002_missing_qa.md
```

## Deploy to AgentCore (ephemeral)

Two IaC paths, both ending in full teardown (see [infra/README.md](infra/README.md)):

```bash
# Terraform (native aws_bedrockagentcore_agent_runtime resource, S3 code mode, no Docker)
cd infra/terraform && terraform init && terraform apply
# ... invoke, capture evidence ...
terraform destroy

# or the AgentCore CLI for the fastest inner loop
agentcore init && agentcore dev && agentcore deploy && agentcore destroy
```

A fresh AWS Free Tier account covers this comfortably.

## Repo layout

```
src/regulated_agents/
  agents/          orchestrator + specialists (Strands)
  rules/           deterministic engine + YAML rulesets
  parsing.py       offline extractor for synthetic docs
  tracing.py       structured audit trail
  app.py           AgentCore Runtime entrypoint
evals/             cases + offline harness (gates CI)
tests/             unit tests, no credentials required
data/synthetic/    generated batch records (no real data)
infra/terraform/   Terraform for the AgentCore runtime (ephemeral stack)
infra/scripts/     ARM64 packaging for the S3 code artifact
infra/README.md    deploy/destroy lifecycle, both Terraform and AgentCore CLI
```

## What this is not

All documents, rules, names, and data are synthetic. This is not a real GMP system, contains no customer material, and is not affiliated with any employer. It demonstrates architecture patterns, nothing more.

## License

Apache 2.0
