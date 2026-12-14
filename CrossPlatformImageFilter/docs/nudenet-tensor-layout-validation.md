# NudeNet tensor allocation validation — 2026-12-14

## Product change

NudeNet preprocessing now converts the resized uint8 RGB raster directly into its final contiguous CHW float32 buffer and divides that buffer by `255.0` in place. The previous expression allocated a float32 HWC conversion, a second HWC normalization buffer, and the final CHW copy. Both implementations return contiguous NCHW tensors; this change removes intermediates and does not claim to remove an ONNX Runtime input copy.

The RGB conversion, black square with top-left placement, Pillow BILINEAR resize, square-size return value, float32 division, and batch dimension are unchanged. Division is retained instead of multiplication by a reciprocal. Detection, confidence thresholds, coordinates, error ordering, NMS, models, runtime options, and configuration are unchanged.

Base: `4d2ce5af44a8e64c496aa33369249ae308462caf`. The runtime delta is limited to `inference/nudenet_decoder.py::_tensor`.

## Exact source contracts

A single bounded source-only run passed **109/109 tests**, with no failures, errors, or skips:

- 96 combinations of eight Pillow modes, four image geometries, and three tensor sizes compare exact float32 bytes with the preserved historical tensor operation.
- A separate scalar float32 oracle covers every uint8 intensity and RGB channel order.
- Additional cases cover top-left black padding, zero-area inputs, invalid sizes, independent output storage, and unchanged source pixels.
- A fake session checks the exact contiguous input submitted by `detect`.
- Two existing NudeNet adapter cases retain output layout, coordinates, confidence, and invalid-shape checks.

The run used Python 3.12.3, NumPy 2.3.5, and Pillow 12.3.0 from the existing runtime. A startup import guard blocked ONNX Runtime, Torch, TensorFlow, OpenCV, and mitmproxy. There were zero attempts to import those engines and zero model constructors or forwards. All 47 frozen source, test, runner, interpreter, and pytest-wheel bindings were unchanged after execution.

## Synthetic allocation and CPU observations

The same run measured three deterministic synthetic RGB geometries at the original 320-pixel tensor size. The fixed plan allowed 48 alternating timing pairs, six allocation pairs, and three tensor-only warmup pairs: exactly 114 tensor preparations. Every baseline/candidate pair retained exact tensor bytes and geometry. Allocation measurement started immediately before preprocessing and captured the peak before hashing the returned tensor.

| Measurement | Historical implementation | Candidate |
| --- | ---: | ---: |
| Median preprocessing process CPU | 2.806926 ms | 2.5565225 ms |
| Median preprocessing wall time | 2.860268 ms | 2.5861745 ms |
| Median traced peak allocation | 2,459,716 B | 1,538,145 B |
| Median traced retained allocation | 1,230,076 B | 1,230,076 B |

In this bounded synthetic sample, median process CPU decreased **8.92%** and median traced peak allocation decreased **37.47%**, or **921,571 B**. Retained tensor storage stayed the same. These are Python/NumPy allocations observed by `tracemalloc`, not total process RSS, native model memory, or device memory measurements.

The unit used CPU 50% on CPUs 0–1, 512 MiB RAM, swap 0, at most 32 tasks and 80 seconds, a private network, and a read-only source tree. Actual service runtime was 7.425 seconds; the recorded cgroup memory peak was 62,476,288 B with no OOM/high/max events or swap. The retained systemd-run result records exit 0. External cleanup found MainPID 0 and no remaining owned cgroup.

## Evidence identity

Evidence group: `nudenet-layout-01`.

| Item | SHA-256 |
| --- | --- |
| Historical decoder | `92ed408fd1cad6bb201e8a7344188e3a8d832b8371331f67f0ce5d9df5e6b8af` |
| Candidate decoder | `99364d708856e659f2163b2e3566061a3679582b18bd32afed5cf77242715ef6` |
| New tensor contracts | `b6d665b1f477c9a6444836d2d240d12cda1a60c22f1384ba1b803961b05123e8` |
| Frozen plan | `d0edb337c9590ad6f21adec7a8cc61c328251f305464a9967917ed4fe39035ec` |
| Runner | `18649b00a2ae7ab653f819a954b5799e4fc2c1b559249d5dbc8d54f676503206` |
| Result | `f7d2ba8505303de56107168e9fb6e65ffaf215aec4f3af9c174fb4eea67a32a8` |
| Raw benchmark | `96caf56c79e38a84943aa6a51281e9bb8351123b860ccbd9210e4c7af2046e1c` |
| JUnit | `988793cbd34ab6f1c426043fd3b857ba380594a29324260af43db2087c0c04f7` |

Independent source review preceded execution and checked the exact decoder and test hashes.

## Acceptance limits

This improvement was developed after the V5 Combined25 result and was not part of that frozen run. V5 source `4d2ce5a` with htrail `1e27bad` passed its original stage 10, then failed stage 25 at **15,315.86 / 12,000 ms**. All 100 output bodies and normal cleanup passed, but the latency failure stops stages 50/100/200 for that candidate. The historical V4 stage 50 remains **38,011.96 / 25,000 ms FAIL**.

The small tensor-preparation improvement does not establish a fix for either latency gap, and does not justify an identical gallery retry. No model run, quality denominator, policy threshold, CPU/RAM allocation, Apple source, workflow, application pin, signing, release, or production deployment was changed by this work.
