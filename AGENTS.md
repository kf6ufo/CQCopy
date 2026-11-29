# CQCopy development context

Repository: https://github.com/kf6ufo/CQCopy

Read `docs/CQCopy_Project_Handoff.md`, `docs/DESIGN.md` and `docs/VALIDATION.md`.
Current priority is trustworthy local recognition/interpretation measured on
authorized radio audio.

- Preserve raw transcripts and token evidence. Callsigns are candidates, not inferred
  transmitter identities; all v0.1 candidates require operator review.
- Keep downloads explicit and normal decoding offline. Disable native runtime
  telemetry before import. Keep ML/live packages optional.
- Keep credentials, weights, private recordings and generated transcripts out of Git.
  Small authorized regression fixtures need provenance.
- Distinguish real platform/audio testing from synthetic and mocked tests.
- Retain Apache 2.0 and update `THIRD_PARTY.md` when reusing source.
- Focus on CLI/audio/speech/benchmark. UI, transmission and logging integrations are
  later scoped tasks.

Install `.[dev,benchmark]`; run `python -m ruff check .`,
`python -m ruff format --check .`, `python -m pytest -q`, and `python -m build`.
Optional local-engine tests are documented in `docs/VALIDATION.md`.
