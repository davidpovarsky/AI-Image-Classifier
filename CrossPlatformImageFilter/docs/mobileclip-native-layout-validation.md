# MobileCLIP native tensor layout validation

## Product change

The qualified float32 identity profile now writes scaled RGB pixels directly into an independent, writable, C-contiguous NCHW tensor. Previously it produced an HWC float32 allocation and returned a transposed view. ONNX Runtime then required another contiguous tensor allocation.

Only the existing exact identity profile takes this path: an ordinary Python float scale in (0, 1], finite float32 three-element mean/std arrays, zero mean and unit std. The arithmetic explicitly uses float32. The guard is evaluated on each call, so profile replacement and in-place mutation remain visible. Other profiles retain their original arithmetic, physical layout, warnings and errors.

RGB conversion, bicubic fitting, centering, tensor shape and values, model files, prompts, precision, policy and thresholds are unchanged. Physical strides intentionally change for the qualified profile. The old tensor-equivalence tests continue to check values, types, shape, ownership, errors and warnings; a separate layout suite checks the new contiguous contract and the exact fallback layout.

Base: `76850e5765884a449b3528d4e50dadc51a3a7d96`, whose MobileCLIP module is identical to V4 `866874b4d5901d85d2e6dd52534d5de8f4b31819`.

| Source | SHA-256 |
| --- | --- |
| Frozen parent mobileclip.py | 442c38ba37636662d80b82ae9ee46509a3754b6ae2a7ef706074fd9880444042 |
| Tested candidate mobileclip.py | a7cb2509b0537293aac103bdb41ab0c5654bc4735dfa6781c794c65558c90dc9 |

## Exact contracts

The new layout suite produced **24 FAIL / 19 PASS** on the exact parent. The final candidate passed **95 tests**, with zero failures, errors or skips: the 43 layout cases, all 51 existing tensor-value contracts and the existing fake-session preprocessing/class-order test.

Coverage includes RGB/RGBA/L/P/CMYK images, portrait/landscape input, output sizes 1/16/256, exact float32 bytes, actual classification handoff, independent writable storage, profile mutations, signed zero, small/nonfinite/large scales, signaling NaNs, unusual shapes and types, warning messages and exception behavior. Native model imports were forbidden during these unit tests. The first two bootstrap invocations could not import the retained pytest wheel overlay; they executed no tests or models and their failure logs remain retained.

## Actual ORT handoff and bounded measurements

A separate experiment used the installed **ONNX Runtime 1.27.0 CPU OrtValue API**, without loading a model or executing inference. Every candidate tensor and OrtValue shared the same data pointer: **80/80**. None of the parent pairs did: **0/80**. All 80 paired tensors and their native OrtValue contents matched bit for bit.

The S2 input is **1 × 3 × 256 × 256 float32**, or **786,432 data bytes**. Eliminating the duplicate native input buffer reduced median traced retained memory from **1,573,463 to 786,839 bytes**. Median traced peak allocation fell from **1,573,463 to 1,017,653 bytes**, about **35.32%**. These are Python/NumPy traced allocations with the tensor and OrtValue both live, not whole-process RSS or total model memory.

The experiment alternated baseline/candidate order across 80 pairs, 20 pairs for each synthetic input. Each timed section includes preprocessing and actual CPU OrtValue construction. Model constructors were guarded and remained zero.

| Synthetic input | Pairs | Parent median process CPU | Candidate median process CPU |
| --- | ---: | ---: | ---: |
| 256 × 256 | 20 | 1.842494 ms | 1.763983 ms |
| 384 × 192 | 20 | 4.880451 ms | 4.333126 ms |
| 96 × 256 | 20 | 3.944083 ms | 3.428909 ms |
| 31 × 17 | 20 | 3.495093 ms | 2.896279 ms |
| All pairs | 80 | 3.579586 ms | 3.130363 ms |

The overall median process-CPU reduction was **0.449223 ms / 12.55%** for this bounded preprocessing-and-handoff experiment. It is not a model, request or gallery speed measurement. The private no-network unit used the existing no-model envelope: CPU quota 50%, 512 MiB memory, no swap, 32 tasks, an 80-second outer bound, original Python 3.12.3 / NumPy 2.3.5 / Pillow 12.3.0 and the original hashed pytest 9.0.2 overlay. Unit tests and benchmark exited zero.

## Relationship to Combined50

The historical Combined50 result remains **38,011.96 ms versus the unchanged 25,000 ms gate**. This source change does not justify an unchanged full-tier retry or acceptance. Stages 100/200 remain unrun.

A separately authorized native diagnostic preserved the original source/models/thresholds and used three original inputs (0/1/24), once each, in a private single-worker unit. All three delivered exact original protected-output hashes. It made 17 native forwards; a prior instrumentation-path failure had made three warmups and no inspections, so the cumulative total was 20. Both attempts are retained.

That diagnostic found one active ORT compute thread; the additional OpenCV thread accrued zero scheduler ticks during native calls. All six observed CLIP executions had the same 382-node graph. Their time outside ORT's profiled model_run ranged from 0.102 to 0.565 ms. The longest call spent 1,725.843 ms within model_run versus 1,726.408 ms at the native boundary. The binding copy is therefore not a credible explanation for the historical 13-second gap.

Zero-input warmups from the two fresh diagnostic runtimes had identical input and output hashes, yet native process CPU differed by 22.0% for the person detector, 24.5% for CLIP and 30.9% for NudeNet. During the completed diagnostic, host CPU pressure (some avg10) ranged from 34.17 to 44.15. These measurements narrow the investigation toward native compute and scheduling variability; they do not prove a single cause for the historical Combined50 failure. Historical runs did not record feed-tensor hashes, which limits exact cross-run attribution. Profiling timings are diagnostic only.

## Receipts

Evidence root: `/mnt/development/projects/agent-evidence/pureline-noam-performance-v5-0ce28aae`. Tensor source, logs, JUnit and benchmark data are under `tensor-layout-01/`; the separate native runs are under `native-diagnostic-01/` and `native-diagnostic-02/`.

| Artifact | SHA-256 |
| --- | --- |
| baseline-pytest.xml | 593f1d72ec27ce84ed9bb25cc6f40d0ce2318cb3e801159bd00336b5a33f1f41 |
| candidate-pytest.xml | a1aa54ff0fa633cf724b3529a1bdb91975aa9b9a9276162e34a3da6dd986eb36 |
| benchmark.py | 095179c587ad562c6559c63a93ae33d80d7e168edcff3a39919e58df80cbc700 |
| tensor-benchmark.json | 5067fa8c2c65948d7eab573642e21e3fc886e5e1c37bd74a6a03d3374e2b8440 |
| native-diagnostic-comparison.json | f77438d68aa185ee3c42ec7cc1bf43a134010c142a66790817d7ba8b68ae2bac |
| native-diagnostic-02/plan.json | ddd9b8eed6426a331cde00ed56f63e466ad4f51ff2b234f073d860aa26560fcd |

The restored model payload was recovered from the existing encrypted archive, verified against its original archive hash and all 12 missing file bindings. Original source and model bytes were preserved; the private diagnostic workers exited and were reaped. This delivery does not change runtime pins, production, release, signing or TestFlight.
