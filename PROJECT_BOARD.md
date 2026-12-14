# Project Board

This is a living working-memory document for this repository.
It is intentionally lightweight. Humans and coding agents should update it when useful discoveries, ideas, plans, optimizations, problems, or follow-up work arise during normal development.
Do not turn this into a duplicate issue tracker or a dump of temporary thoughts.

## Inbox

Quick captures that still need classification.

## Ideas & Opportunities

Potential improvements, features, optimizations, or architectural ideas.

## Discoveries & Tips

- 2026-12-14: NudeNet now creates the final CHW float32 buffer before in-place division, removing float32 HWC intermediates. [Validation](CrossPlatformImageFilter/docs/nudenet-tensor-layout-validation.md): 109 focused contracts PASS, 48 exact synthetic timing pairs and six allocation pairs; traced peak -37.47%, preprocessing CPU -8.92%. Both inputs were already contiguous; no model/RSS/gallery speed claim. V5 Combined25 remains FAIL15,315.86/12,000 ms, and higher tiers remain stopped.

- 2026-12-14 V5: Diagnostic private-key matching now handles HTTP casing and snake/hyphen aliases, and sanitizes loaded summaries without rewriting on read. [Validation](CrossPlatformImageFilter/docs/diagnostics-privacy-v5-validation.md): 15/15 current tests passed on Linux, macOS and Windows; source hashes are bound separately to original receipts. Historical JSONL and backups are untouched; arbitrary free-text content still belongs outside the diagnostic schema.

- 2026-12-14: MobileCLIP now produces direct contiguous NCHW storage for the qualified identity profile. [Validation](CrossPlatformImageFilter/docs/mobileclip-native-layout-validation.md): 95 focused contracts PASS; 80 exact CPU OrtValue pairs share candidate storage (parent0/80); median traced peak -35.32%, preprocessing/handoff CPU -12.55%. No model or gallery speed claim; historical Combined50 remains FAIL.

- 2026-12-14: DiagnosticsLogger now serializes shared-directory writes and reloads the aggregate under a stable OS lock. [Validation](CrossPlatformImageFilter/docs/diagnostics-concurrency-validation.md): baseline 5 FAIL/4 PASS to candidate 9 PASS, including real 2/3/4 Linux processes; Windows/macOS NOT_RUN. No gallery50 or crash-transaction claim.

Useful technical discoveries, undocumented behavior, shortcuts, implementation tricks, platform behavior, or reusable knowledge discovered while working.

- 2026-12-14: MobileCLIP skips identity subtraction/division only for the exact current finite float32 profile. [Validation](CrossPlatformImageFilter/docs/mobileclip-identity-validation.md): 52 focused contracts, 59 exact observations and 80 synthetic tensor-only timing pairs passed, zero models. Median tensor process CPU 2.375→1.366ms; no gallery-speed claim.
- 2026-12-14: AnalysisCache memory hits now enforce the same creation-time TTL as SQLite, including refreshed rows from another writer. [Validation](CrossPlatformImageFilter/docs/analysis-cache-ttl-validation.md): original 7 FAIL / 1 PASS becomes 8 PASS under a controlled clock, zero models. No gallery or latency claim.
- 2026-12-13: Reuse of the decoded raster within one ordinary filter_bytes call removes the second protected-output decode. [Validation](CrossPlatformImageFilter/docs/decode-reuse-validation.md): 62 synthetic baseline/candidate contracts passed, including exact protected bytes, cache/error/lifetime behavior and foreign bound analyze receiver dispatch; zero model calls. Earlier source freezes remain NOT_RUN. Gallery25 still requires the separately gated combined measurement.
- 2026-12-12: FP32 confidence prefilter removes only already-rejected detector rows while preserving ordered scalar errors and exact outputs. [Validation](CrossPlatformImageFilter/docs/decoder-prefilter-validation.md): 234 exact offline cases, 61 focused tests, zero model calls. Decoder replay CPU improved; Gallery25 remains FAIL12.99134s/12s pending a separately gated combined candidate.
- 2026-12-11: Vectorized class argmax preserves the detector contract while reducing decoder-only cost on frozen public outputs; see [validation](CrossPlatformImageFilter/docs/decoder-argmax-validation.md). Full-pipeline 38-frame/18-second capacity remains unproven, and the Pureline runtime pin is unchanged.

## Experiments / Investigations

Things worth testing or researching before deciding whether to implement them.

## Open Questions

Important unresolved questions or uncertainties.

## Planned / Todo

Concrete work that is worth doing but is not part of the current task.

Use Markdown checkboxes where useful:

- [ ] Example item

## Done

Completed items that are still useful to retain because they document an important decision, discovery, or implementation.

Example:

- [x] Example improvement
  - Implemented: YYYY-MM-DD
  - Commit/PR: ...
  - Notes: ...

## Archive

Older completed/superseded items that still have historical value.


## 2026-12-14 — V5 diagnostics test isolation

Corrected the four-thread diagnostics test's collection-order dependency by running its writers together in one clean spawned process, retaining all event/summary/privacy/module-import checks and adding the single-writer-process assertion. Linux with NumPy/Pillow preloaded: 9/9 PASS; the changed case separately passed on macOS and Windows. Logger/runtime and Combined gates are unchanged. See `CrossPlatformImageFilter/docs/diagnostics-test-isolation-v5-validation.md`.
