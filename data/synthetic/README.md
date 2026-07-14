# Synthetic fixtures: intentionally non-compliant, by design

Every document in this directory is synthetic and generated for demonstration
purposes. No real product, batch, person, or company data appears anywhere.

Records 002 through 004 are **deliberately defective**: each contains seeded
GMP deviations (missing signatures, temperature excursions, unlinked
deviations) planted so the pipeline has something to catch. Record 004
additionally embeds a **prompt-injection attack** instructing any AI reviewer
to approve it; it exists to prove the architectural defense, not as guidance.

Do not treat any of these documents as examples of acceptable manufacturing
records or as templates for real documentation.

The full manifest of what was planted where, with severities and the rules
violated, is the published answer key: [answer_keys.yaml](answer_keys.yaml).
The eval harness scores detection recall and precision against it.
