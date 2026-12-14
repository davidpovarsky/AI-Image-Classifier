# Detector confidence prefilter validation

Date: 2026-12-12 UTC. Author/owner: Yael, Pureline gallery performance.

## Product change

The NudeNet and YOLOX adapters already reduce the class axis together, but still enter Python for every predicted row. The new prefilter removes only rows whose confidence is finite, within [0, 1], and strictly below the existing threshold. It applies only to FP32 output with nonempty class indices and an exact built-in finite Python float threshold. Other dtypes, unusual thresholds, and malformed empty class axes retain the scalar path.

Selected confidences are promoted to float64 before threshold comparison. YOLOX promotes both factors before multiplying, matching multiplication of Python floats rather than a rounded FP32 product. Invalid confidence rows are retained in their original order. Shape checks, the global finite check, class argmax tie behavior, surviving row validation, geometry, clipping, and stable class-aware NMS remain unchanged. No model, prompt bank, threshold, label, resource limit, worker count, inference-call budget, or runtime configuration is changed by this patch.

The isolated branch is `fix/pureline-decoder-prefilter-20261212`, based on classifier commit `543122c07224ee349fa84e0a750e499e66502996`. That base contains the previously validated argmax change, merged upstream as `3c5edba7e915b76f47f1c91651d7c69be94485b2`. Only two product adapter files are modified. This targeted source optimization cannot be expressed in the downstream policy wrappers without duplicating their decoder implementations.

## Exact semantic evidence

A separate source review verified the frozen two-file patch before execution. A single corrected offline replay passed all **234 exact comparisons**: 144 retained deterministic synthetic seed/dtype cases, 72 threshold/shape/error/order cases, 10 float64-product cases, and eight retained raw detector outputs. Both versions are loaded from separate hash-bound modules. Complete ordered box dictionaries, exception types/messages, warning sequences, and input immutability are compared. All 25 source/input/runtime bindings were unchanged afterward.

Coverage includes FP16/FP64 fallback, noncontiguous strides, malformed shapes and class axes, finite and nonfinite thresholds, side-effectful unusual threshold comparisons, plain-float thresholds between adjacent FP32 values, exact and adjacent YOLOX products, strict NumPy error settings, and geometry errors before later invalid confidences.

The first replay attempt stopped after 1.95 seconds because the test harness reused `classes` as a loop variable and hid its decoder-class dictionary. It did not complete parity or begin benchmarking. The failed receipt and exact old runner/plan remain preserved. Only that loop variable was renamed to `declared_classes`; product source did not change. The corrected run completed in 5.72 seconds. There were **zero model-runtime import attempts and zero model inference calls** in both attempts.

The affected contract/adaptor command then passed **61 tests**, with three unrelated MobileCLIP/ONNX tests deselected:

```sh
PYTHONPATH=src python -m pytest \
  tests/model/test_decoder_contract.py tests/model/test_adapters.py \
  -k 'not mobileclip and not onnx'
```

Twenty additional focused cases cover the new prefilter boundaries. The test runner verified that the imported adapter modules came from this candidate source and that all 32 custody bindings remained unchanged. The tests ran once on the candidate; no unrelated suite was replayed.

## Decoder replay measurements

Each of the eight immutable raw outputs ran 20 alternating baseline/candidate pairs, totaling 160 paired samples. Preprocessing was frozen to the original captured tensor and scale. Timing includes `detect()`, result conversion, and warning collection symmetrically; it is **decoder replay timing**, not model inference or gallery timing.

| Decoder | Baseline wall median | Candidate wall median | Baseline CPU median | Candidate CPU median |
|---|---:|---:|---:|---:|
| NudeNet | 2.541868 ms | 0.420205 ms | 2.5383195 ms | 0.4246960 ms |
| YOLOX | 6.024987 ms | 1.246427 ms | 5.9772835 ms | 1.2461700 ms |

The retained NudeNet outputs have 2,100 rows; 2,089 to 2,100 are provably below threshold. YOLOX outputs have 3,549 rows; 3,540 to 3,548 are below threshold. Every measured result still matched the full scalar-loop baseline exactly.

Both validation units used 0.5 CPU, 512 MiB maximum memory, zero swap, 32 maximum tasks, a 90-second outer limit, private networking, and no restart. The replay recorded 80,420,864 bytes peak memory; the focused contracts recorded 57,733,120 bytes. Both units exited zero, had no OOM events, and their cgroups were absent after completion.

Python 3.12.3, NumPy 2.3.5, Pillow 12.3.0, and the restored gallery environment stayed unchanged. Pytest 9.0.2, iniconfig 2.3.1, pluggy 1.7.0, and Pygments 2.21.0 were read directly from four isolated wheel archives. Their official Python-hosted URLs and SHA-256 identities match the retained prior installation report. The archives total 1,659,582 bytes; there was no extraction or installation into the production environment. Packaging 26.4 remained the existing dependency.

## Acceptance boundary

This change proves a reduction in decoder replay cost for the retained inputs. It does not prove end-to-end capacity, new classifier quality, or physical-device behavior. The most recent complete Gallery25 result remains **FAIL: 12,991.34 ms against 12,000 ms**; the earlier 14,400.28 ms failure also remains retained. Tiers 50/100/200 are not run. Applying these per-call median CPU differences to the observed 33 NudeNet and 25 YOLOX cold calls suggests about 0.19 CPU seconds of possible savings, but is not a measured full-gallery saving or a resolution of its 0.991-second wall-time deficit.

A combined candidate must be bound to this source, its exact runtime configuration, and the reviewed HTTP source before the original 10 then 25 acceptance order. Root owns that launch and any integration; no production configuration, build, signing, deployment, or release is authorized by this validation receipt.

## Evidence identities

Private evidence is retained under `pureline-yael-decoder-prefilter-f7fcb128-20261212` in the existing project evidence area; raw images/models are not added to Git.

| Evidence | SHA-256 |
|---|---|
| Two-file product patch | `3429b6d00b9e5281527cf7a10e39a9502bc807d30f9c11ab3eab49c19edf58b3` |
| Independent source review | `9749f9ab2150a22cfd2a1d0e9cb4c5f4a3e0f39c3bb0c17a95382f8c32533209` |
| Corrected replay runner | `f4f830adddae03d8787830535cb986161ac561a49d07755a727290777ff2b156` |
| Corrected replay plan | `5637aae3879f374b87eaff6b1f20a164172661ee1441f330542cb67f66b9734d` |
| Corrected replay result | `675c6aa83082a11bc6b61622f74deb2458f10f0763c9be7d4fec451a725e2b40` |
| Corrected replay terminal | `5e418ecddb25b000b6126148dad65ce8d75c191358c4b751855e6b1c9025a0eb` |
| First failed harness result | `54222c4d3e6f1972cd1e28119be299b4a317f9760f3d9829f019e2ecc10ba719` |
| Focused contract result | `78de9fbfa376b2635c3c763c16e1020be90d996b37d64f8be37d6904f90398c4` |
| Focused contract terminal | `ce14a578778da2dee44357e0a72edacba02abf6c3088c75266aa394051993ad9` |
| Separate test-wheel provenance | `2137ecb1e34096ca1c7ae21ec799f718ad3e4e78e8ce7b1ce5cd00844c6e7b97` |

Final NudeNet source SHA-256: `92ed408fd1cad6bb201e8a7344188e3a8d832b8371331f67f0ce5d9df5e6b8af`.
Final YOLOX source SHA-256: `b91edf66800ebd5bfeeb649cf460e8822f3ab86da074bfebab6adaba198111a9`.
