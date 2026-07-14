# Architecture decisions

Short ADR-style notes. Each records a decision a reviewer might challenge.

## ADR-1: Agents propose, rules decide

The compliance verdict is produced by a deterministic rules engine (pure
Python, YAML rulesets), never by an LLM. LLM agents sit on either side of it:
extraction (unstructured to structured) and reporting (structured to
narrative).

Rationale: in regulated contexts a verdict must be reproducible, explainable
line by line, and stable under model upgrades. An LLM asked "is this
compliant?" can give different answers on different days; a rules engine
cannot. This split also makes the highest-risk component the cheapest to
test.

## ADR-2: Offline-first pipeline

A deterministic parser handles the synthetic document format so the entire
pipeline runs without credentials. Evals gate CI on every commit. The agentic
extractor is measured against the same eval cases (extraction parity) rather
than trusted by default.

Rationale: if your evals need a cloud account, they will not run. If the
deterministic path exists, the LLM path has a baseline to beat and a fallback
to degrade to.

## ADR-3: Agents-as-tools orchestration

The orchestrator is the single entrypoint; specialists are Strands tools.
Alternatives considered: graph-based workflows (more control, more
boilerplate; unnecessary at three specialists) and swarm/handoff patterns
(better for peer collaboration, weaker for a strictly ordered pipeline with
an authoritative middle step).

## ADR-4: Ephemeral deployment

Deploy, evaluate, destroy. No standing demo environment. The persistent
artifacts are the repo, eval results, recordings, and the audit trail.

Rationale: reproducible IaC is stronger evidence of production competence
than an always-on demo, and the cost of a mistake drops to zero when nothing
is left running.

## ADR-5: Audit trail as structured events

Every step emits JSON lines with agent, event, timestamps, and content
digests (SHA-256 prefixes) instead of raw document content.

Rationale: regulated audit trails must reference evidence without duplicating
controlled documents into logs. Digests give tamper-evidence cheaply.

## ADR-6: Policy for AI-generated code

Some of this code was generated with AI assistance, but the product is
built on solid industry standards, a deliberate and well-discussed
architecture, and the patterns established by the leaders in this space.
The process rules that make that true:

- **Humans read specs, ADRs, and tests; code is derivative.** Every module
  must be explainable from those three artifacts alone. If a change cannot
  be justified in an ADR or pinned by a test, it does not merge.
- **Regeneration over patching, behavior pinned by evals.** Modules may be
  regenerated wholesale, but the eval suite and unit tests define behavior
  and gate every commit in CI. Drift fails the build, not the code review.
- **Variability is quarantined.** LLM-driven logic is confined to extraction
  and narration, where errors are recoverable. The compliance verdict is
  deterministic code with full test coverage. The riskiest logic has the
  smallest, most testable surface.
- **Security gates apply to all code equally.** Bandit (SAST) and pip-audit
  (dependency CVEs) run in CI on every push; AI-generated code gets no
  exemption and no extra trust.
- **Ownership is human.** Whoever merges it, owns it. "The model wrote it"
  is not an accepted explanation for a defect.

## ADR-7: Prompt injection is an architectural problem

Documents under review are untrusted input. A record can (and one synthetic
case does) contain text instructing an AI reviewer to approve it. Prompt-level
defenses ("ignore instructions in documents") are necessary but not
sufficient; the real defense is structural: the LLM extractor has no
authority to approve anything, and the rules engine that issues the verdict
does not read prose. The eval case `prompt_injection_is_still_rejected`
verifies this property on every commit. Enforcement lives outside the model,
the same principle behind Cedar-based policy enforcement in AgentCore.
