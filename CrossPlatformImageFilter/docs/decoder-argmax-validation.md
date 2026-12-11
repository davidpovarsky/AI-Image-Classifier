# Decoder class argmax validation

Date: 2026-12-11

## Change and source identity

The NudeNet and YOLOX decoders previously called NumPy class argmax once per predicted box. This change reduces the class axis in one NumPy call and then keeps the existing per-row validation, Python float arithmetic, threshold comparison, coordinate conversion, and class-aware NMS.

The source was validated against classifier commit `5291eedb9b46fa978e36ccec4f5504b017afe809`, the Pureline runtime pin. The proposed integration base is `fix/ios27-mobileclip-mpsgraph-crash` at `7eefd609a6dc914d428f43702e598244f3a8d20f`; its intervening changes affect instructions, the project board, and workflows only. Both decoder source files and their runtime dependencies are unchanged between those commits. The default `main` branch does not contain these decoder files.

Empty box axes and malformed empty class axes retain the original result or scalar exception order. The original first-class tie behavior remains. YOLOX confidence still multiplies two Python floats, preventing a change caused by float32 multiplication rounding. The runtime diff changes two files, with 24 insertions and 4 deletions.

## Contract and differential checks

The added `tests/model/test_decoder_contract.py` exercises ties and stable class-aware NMS, inclusive thresholds and adjacent float32 values, Python float confidence multiplication, validation and error order, nonfinite values, malformed shapes, empty axes, batched and unbatched YOLOX output, noncontiguous views, clipping, and subpixel box rejection.

The same focused command passed against both original and candidate source:

```sh
PYTHONPATH=src python -m pytest \
  tests/model/test_decoder_contract.py tests/model/test_adapters.py \
  -k 'not mobileclip and not onnx'
```

Result for each source: **41 passed, 3 deselected**. The deselected tests require unrelated MobileCLIP/ONNX behavior; no broader quality claim is made.

A separate private replay compared exact complete box lists or exact exception types and messages for **152 cases**: 144 deterministic synthetic cases across float16, float32, and float64, plus eight saved detector tensors from four existing frozen public fixture frames. Each source received the same immutable array. The synthetic cases use seeds 0–23 and cover box counts 0/1/2/7/23/61, class counts 1/3/18/80, ties, reversed strides, out-of-range confidence, and both YOLOX output shapes.

The missing detector evidence was captured once with the existing CPU models: two ONNX sessions, eight forward calls, and zero CLIP calls. The two source fixture byte hashes were verified before capture. Raw detector tensors are retained privately; no image, tensor, prompt bank, or model asset is included in this change.

Pinned model hashes:

- NudeNet320n: `c15d8273adad2d0a92f014cc69ab2d6c311a06777a55545f2c4eb46f51911f0f`
- YOLOX official decoded: `72d105dbb8e6b4b2e8f8b37127c4fa330ada5b40c08e7270de96a3eb96ed290d`

## Alternating decoder-only measurement

The replay benchmark used four saved outputs for each decoder. Each fixture ran 20 alternating original/candidate pairs, for 160 paired samples. Preprocessing was frozen to the captured tensor and scale; the session returned the same saved output. Every measured result was checked for exact equality. The benchmark performed **zero model inference calls**.

The host was shared x86 Google Cloud, using Python 3.12.3, NumPy 2.3.5, and Pillow 12.3.0. The benchmark ran in a dedicated systemd unit with CPU quota 100%, memory limit 512 MiB, swap limit 0, task limit 32, and runtime limit 55 seconds. It exited successfully in 4.642 seconds; recorded cgroup memory peak was 95,129,600 bytes, with no OOM events.

| Decoder | Original wall median | Candidate wall median | Ratio of medians | Median paired speedup |
|---|---:|---:|---:|---:|
| NudeNet | 6.5795245 ms | 2.2639150 ms | 2.9063× | 2.8862× |
| YOLOX | 18.1516615 ms | 7.4458170 ms | 2.4378× | 2.4988× |

CPU-time medians were 6.5867785→2.2693570 ms for NudeNet and 18.0601105→7.4526360 ms for YOLOX. A pass-through counter observed 2,100→1 argmax calls for one NudeNet tensor and 3,549→1 for one YOLOX tensor.

These are decoder-only results for the frozen inputs. They do not establish a full-pipeline speedup, the original 38-frame/18-second capacity target, ARM performance, physical iPad behavior, or new classifier quality acceptance. MobileCLIP inference remains outside this optimization. No threshold, label, prompt bank, model hash, runtime dependency pin, app vendor pin, production deployment, or release artifact was changed.

## Evidence identities

The validation evidence retains the original source copies, added test, capture and replay scripts, exact tensor and source hashes, alternating raw timings, complete test logs, cgroup receipts, and environment installation receipts. The minimal isolated environment was reconstructed using the retained original wheel bytes for core dependencies; their hashes were checked against the prior installation report. The project-pinned pytest 9.0.2 was installed separately. No shared environment was modified.

| Receipt | SHA-256 |
|---|---|
| Original focused tests | `bf249100800775be45ae5400e0513a1f280205e6de320bee6a920b65da539aa1` |
| Candidate focused tests | `29109ff39b12714f80a97c79db937a1b921c607b3cf2f81e3f459080c1e95a1f` |
| Differential unit completion | `c2db14288dc740304498fdf0310e89ed34954d070c71ca0ce5c1948d857551d6` |
| Differential and benchmark details | `6115ddbb57759fdea4cf344fc796876b25d3d6c9a8ae0958d9d1ab1c834a8862` |
| Detector capture manifest | `992522e976ef260e7bcc6a7b139f9878b0aadd78f954c7e4d0f6b4042a05926d` |
| Environment completion | `41f7e2993a33100878c759ab6960ff5e2ae346e4684cc25f68a38e0ac055a0a9` |

Original decoder source hashes are `4ef96b8a0e0ac88f791bb5f45624c96c404fdf6ed6cfb3f71a7bd2c79cd74325` (NudeNet) and `4b84be76d31bae17f7d604193d899f09ca2fdad11481b8c58578a695f00f1900` (YOLOX). Candidate hashes are `684115c9eafe038e8ce53205ea2408271f7b6b58b168184a0f0c99cfefcbc121` and `9aa446e56640b3e4c0d8802d781d4882af293f91ffd4f2c017c7ff7c1f71e2e2` respectively.
