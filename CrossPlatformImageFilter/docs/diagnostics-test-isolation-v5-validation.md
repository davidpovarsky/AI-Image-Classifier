# Diagnostics concurrency test isolation — V5

Date: 2026-12-14. Owner: Erez, conv-0ce28aaefdba4a4c83d0e3f08186425a.
Base: AI-Image-Classifier 4d2ce5af44a8e64c496aa33369249ae308462caf.

## Observed failure and correction

The existing four-thread test inspected all of its process's imported modules. When tensor tests had already imported NumPy/Pillow during collection, it failed with `model module imported` even though all 96 event rows, privacy assertions, persisted summaries, and the existing observer matched. The original integrated run remains recorded as 117 PASS / 1 FAIL, followed by the same case passing in a clean process. It is not relabelled as a fully passing run.

A focused baseline on the unchanged test with NumPy/Pillow preloaded reproduced that single failure on 2026-12-14. The test now starts one clean process using the same explicit `spawn` context already used by the multiprocess cases. Its four threads still contend within one process and write into the existing observer's directory. All original content/privacy/module-import checks remain unchanged, and a new assertion confirms all four writer receipts have that child process's PID. The process has bounded joins and owned-process cleanup.

This is a test-only change: no logger, tensor, runtime, configuration, model, workload, threshold, or Combined receipt was modified.

## Targeted verification

| Environment and scope | Result | Evidence |
| --- | --- | --- |
| Linux; all nine original diagnostics tests with NumPy/Pillow preloaded in the collector | 9/9 PASS, 0.669 s | Parent preloads no longer contaminate the child dependency guard |
| macOS 27.2.1 / M4 / Python 3.12.16; four-thread case only | 1/1 PASS, 0.08627 s | Log SHA-256 f15496e9f0120af0691e7d62908aca8d95448798fe3cbb987c026b11b8f7b224 |
| Windows 11 / Python 3.12.5; four-thread case only | 1/1 PASS, 4.4615 s | Log SHA-256 d6449d484ffaf873de722d1c9d73243dd1b2c3ce2c5f1956648ffa29816bfb61 |

Both native-platform checks observed 96/96 events, correct persisted and observer summaries, one PID for all four writers, no worker errors or forbidden module imports, no leftover child, and unchanged source bindings. These are independent targeted cases; no new full cross-platform 15-test run is claimed.

Test file SHA-256: f99c4a82c37c4f216ccd7037b52ba078ce33262eaa4b4325038aef112391403d.
Unchanged logger SHA-256: 0247e0fc105c2466108c5a9f57ad497a210d2414fb6dbab6dd2c0be9f59327be.

The earlier 15/15 product diagnostics checks on Linux, macOS and Windows remain valid for the unchanged logger. This correction does not change the separate Combined25 performance failure or authorize later load tiers.
