# MobileCLIP identity normalization validation

## Source change

The standard MobileCLIP profile scales RGB pixels to float32 and uses mean zero / standard deviation one. Its prior preprocessing expression still allocated full-raster subtraction and division results for this identity normalization.

The candidate skips those two arithmetic passes only when the scale is an ordinary Python float in (0, 1], the current mean and standard deviation are exact three-element NumPy arrays of float32, both are finite, every mean is zero, and every standard deviation is one. It checks the current arrays on every call, including in-place changes. Every other profile, scale or type uses the original arithmetic expression.

RGB conversion, bicubic fitting, centering, scaling, transpose, tensor shape and classifier behavior remain unchanged. The optimization returns independent writable result storage and does not change model precision, weights, prompts, thresholds, policy or runtime pins.

## Exact contracts

The bounded validation compared the exact parent module from `e330cd2ede9b5a27bb1d15b5a009d2e7d961df73` with the candidate. It passed 52 focused tests with 59 observation comparisons and zero failures, errors or skips:

- RGB, RGBA, grayscale, palette and CMYK images; output sizes 1, 16 and 256.
- Positive, zero, negative, nonfinite, very large and subnormal scales; NumPy scalar and boolean scale types.
- Changed mean/std, zero and negative std, NaN, infinity and signaling NaN, float64/float16/integer values, lists, scalars, unusual shapes, negative zero and ndarray subclasses.
- Profile replacement, in-place mutation, read-only profile arrays and repeated calls.
- Exact result bytes, type, dtype, shape, strides, writeability and C/F contiguity, plus warning categories/messages and exception types/messages.
- Independent result ownership and unchanged input/profile arrays.
- The existing fake-session preprocessing, softmax and class-order contract.

The new repository tests embed the exact original `_tensor` method as a standalone oracle. The frozen run additionally loaded and hashed the complete parent module. Model imports, constructors and inference calls were guarded and remained zero.

## Synthetic tensor-only timing

After the contracts passed, the same bounded run measured 80 paired calls to `_tensor` using four synthetic image sizes and 20 pairs per image. Baseline/candidate order alternated. Both received one preprocessing warmup per image, and every timed pair was checked for exact tensor bytes, dtype and strides. Output size was 256; only the ordinary identity profile was timed.

| Input size | Pairs | Original median process CPU | Candidate median process CPU |
| --- | ---: | ---: | ---: |
| 256 × 256 | 20 | 1.430904 ms | 0.432738 ms |
| 384 × 192 | 20 | 2.947520 ms | 1.811713 ms |
| 96 × 256 | 20 | 2.476602 ms | 1.422400 ms |
| 31 × 17 | 20 | 2.185924 ms | 1.127675 ms |
| All 80 pairs | 80 | 2.375192 ms | 1.366376 ms |

The overall median process-CPU ratio was 0.57527 (42.47% lower for this tensor-only sample). Overall wall medians were 2.369541 ms and 1.361651 ms. These results measure synthetic preprocessing under the recorded quota; they do not measure inference, loading, request latency, model accuracy or gallery throughput. No gallery speedup is inferred.

## Preserved attempts and environment

Attempt01 failed before Python executed because its previously retained runtime executable was absent. No tests or models ran. Its plan, terminal result and initial source/test snapshots remain preserved; it is not a successful validation.

Before the second freeze, the source guard gained two explicit finite checks, preserving signaling-NaN warning behavior. Two sNaN contract cases were added, and the test oracle was made usable without the frozen-run environment override. The initial runtime-source SHA was `11c7cc74d0cd8cfeecf7ba361f974cd005e3006e7b24424947da3d4138a36b9a`; the tested final source SHA is `442c38ba37636662d80b82ae9ee46509a3754b6ae2a7ef706074fd9880444042`. No source changed after the passing run.

Ido restored the original 51 hashed packages offline into a new read-only runtime. Restoration receipt `02b97a7d4f5a6e691985bb682e33bc8ec58215001ddb67e3924b98717be0c0d7` was read and bound; the previous missing runtime was not modified. Attempt02 used Python 3.12.3, NumPy 2.3.5, Pillow 12.3.0 and the original pytest 9.0.2 wheel overlay.

Attempt02, SentinelX job `job_2accf8474548`, ran at 2026-12-14 00:19:50–00:19:56 UTC. All 58 bindings were readable as ubuntu before execution and unchanged after execution. The original no-model limits remained CPU quota 50%, 512 MiB memory, swap zero, 32 tasks, private network, read-only system paths, 80-second unit and 90-second whole deadlines, with the original disk/memory/pressure floors. The unit exited zero, its cgroup was absent afterward, and no OOM events occurred. Recorded cgroup memory peak: 51,847,168 bytes.

## Receipts

Evidence root: `/mnt/development/projects/agent-evidence/pureline-yael-preprocess-449e7f70-20261214`. Attempt02 files are under `attempt02/`.

| Artifact | SHA-256 |
| --- | --- |
| attempt01 contract-terminal.json | e2fd18dbc186b659ff7b3883ee36dcea466ab23965ff1c783f80e3963205fbaf |
| attempt02/contract-plan.json | 03e2d10b900822dcbacf6b2df71a6b8e9f36cf5160c0b4677edc9af04abc3e1d |
| attempt02/contract-launcher.py | 3fe5d7f52dcbf0958f94d00c31e5a7b3939c26a6f8bb20c8e54fb0f927308389 |
| attempt02/contract-terminal.json | aeb77b61bb6438bdee42b24b81e4a11f1519d5b89b7c1f1d5a1a7e12401bce30 |
| attempt02/contract-receipt.json | f172b462d5b81091c769bb02d091a6b9a6135d2d7e1fd18ca4a745b9575d3fd4 |
| attempt02/observations.json | e582470e6741cc2db02000b57568e8abb561933104708efd95868ee71bb5353a |
| attempt02/tensor-timing.json | 022f0813519b2c3f0da5d3c675c99b5a8a5ba40747fcefe6fc890e03840d951c |
| tests/unit/test_mobileclip_tensor_identity.py | 1ada87c1fc869c0fd8715aadf748ec9aeb211a3a3c4972ad4f8ede55ec9c929c |

The original decoder and decode-reuse evidence is retained without redundant broad reruns. Combined FIRST10 remains its previous FAIL (8,483.85 / 5,500 ms), original gallery25 remains FAIL (12,991.34 / 12,000 ms), and later combined tiers remain NOT_RUN pending separately gated execution by the assigned owner. This source delivery performs no merge, deployment, release or model execution.
