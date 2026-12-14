# Decode reuse validation

Validated on 2026-12-12 at 23:07 UTC (2026-12-13 at 01:07 Asia/Hebron).

## Change and preserved behavior

The existing ImageSafetyPipeline decoded a cache-miss image in analyze, then decoded the same content again before a blur or replacement. The private analysis helper now returns the decoded image alongside its outcome. The ordinary filter_bytes call reuses that image only in its own local variables. Public analyze still returns only FilterOutcome, and its signature is unchanged. Nothing stores a raster on the pipeline, cache, report or result.

The fast path requires both the original analyze function and the current pipeline as its bound receiver. Subclass overrides, instance wrappers, class-level monkeypatches and an analyze method bound to another pipeline retain the original dynamic-dispatch path. Independent API review found the foreign-receiver case before execution; the additional receiver check prevents accidentally changing the selected policy, cache or inference providers.

An analysis-cache hit has no decoded image. BLUR/REPLACE therefore still decode once before rewrite and preserve decode errors. ALLOW/ERROR cache hits do not decode. Cache insertion and diagnostics remain before rewrite; hit-response deepcopy, policy evaluation, reports, FP32 preprocessing and protected output bytes are preserved.

Source review of the bound NudeNet, YOLOX, MobileCLIP, crop, face-fallback and coverage paths found no mutation of the original decoded raster. Their image conversions, resizing, padding and tensor construction use copies or newly allocated objects. Policy and diagnostics receive response data rather than the image. This proof concerns the currently bound adapters; it is not a claim about arbitrary future inference plugins.

## Frozen source

Base commit: d5e3434d210232968d96dd26aa0b5808c8c8c10c. This retains both previously validated decoder prefilters without modification.

| File | SHA-256 |
| --- | --- |
| src/local_image_filter/pipeline/service.py | 2ae8aca880d44fdbe8f7d2c20bc2e5fb4f8aab44916673b308be0eefe2ef746b |
| tests/unit/test_pipeline_decode_reuse.py | 7a8c393a8101798c743fb8d171319a883b2da456bffca7d1368bf3b5800bc49d |
| Original service used as baseline | 772cd5ed67952e04576eacbb96a2486deaa756afff0f0722bc60625195df75cf |

The complete earlier source/plan/launcher freeze remains in review-v1-NOT_RUN. The earlier test source before the deterministic stream-repr correction also remains NOT_RUN. Neither freeze was executed.

## One actual contract run

All 62 tests passed, with zero failures, errors or skips. There were 62 retained observations and 46 source/runtime/overlay bindings unchanged before and after execution. The baseline and candidate service modules were loaded from separate SHA-bound paths with identical shared dependencies.

| Contracts | Cases |
| --- | ---: |
| ALLOW/BLUR/REPLACE/ERROR across PNG, oriented JPEG, WebP, downscaled and tiny inputs | 20 |
| Public analyze and protected cache hits | 4 |
| Decode, policy, cache, diagnostics and rewrite errors | 7 |
| Malformed content behind a protected cache hit | 2 |
| Reported fake-inference failures | 6 |
| Subclass, instance and class-level analyze overrides | 12 |
| Successive requests and raster release | 2 |
| Reentrant request separation | 1 |
| Foreign bound analyze receiver: policy, cache and providers | 4 |
| Actual tensor preprocessing without session construction | 3 |
| Public signatures | 1 |
| Total | 62 |

Complete outcomes, report fields, diagnostic events, error type/reason/text and protected bytes matched. Clocks and UUIDs were deterministic in the tests. Corrupt-image input used a BytesIO subclass with a fixed representation so Pillow's complete error could be compared without unrelated allocation addresses; error fields were not normalized or removed.

The ordinary protected cache-miss path used two decodes in the baseline and one in the candidate. Protected cache hits still used one additional decode after analysis-only priming. Custom and foreign-receiver dispatch retained its original decode counts. Weak references confirmed no image retention after success, propagated failures or reentrant completion.

The runner prohibited model-runtime imports, native session construction and native inference. All three attempt counters remained zero. Actual preprocessing tests used uninitialized adapter instances only to call tensor preparation on synthetic images. The earlier 61 decoder tests were not rerun.

## Execution and receipts

The existing bounded contract launcher was adapted to a distinct unit, pureline-noam-decode-reuse-f7fcb128-01. It used the original pinned Python environment and a separate 1,659,582-byte copy of four previously SHA-verified pytest wheels. No production installation or runtime modification occurred.

Limits were 50% CPU, 512 MiB memory, zero swap, 32 tasks, private networking and a 90-second whole-operation limit. The unit work limit was 80 seconds. Actual wall time was 16.884 seconds, with 16.332 seconds inside the runner. The sampled cgroup memory.peak was 79,278,080 bytes; memory events reported no OOM or limit hits. The original unit log is retained unchanged. Exit was zero, the cgroup was absent, and a subsequent read found the collected unit inactive/dead.

Evidence root on the coordination host:

/mnt/development/projects/agent-evidence/pureline-noam-transport-f7fcb128-20261212/decode-reuse

| Retained artifact | SHA-256 |
| --- | --- |
| contract-plan.json | 02e53c24dc117f59b82450065851578bcdb2574093c447cddb6f6511add2ae87 |
| run_contracts.py | f7e0c9ee862dd6541a8b68cdd238042b25fbc17747bfddc3ecc0a68ff467f477 |
| contract-launcher.py | 9852c083e2b8ca7d861b99b7e23dd213904ae13e6bcc5a9c50a0cfa2a04ca80c |
| contract-receipt.json | cfa51b9be3d5d3aa45dc15fc573d3468e2a3ece11b37feca7272376098f0e132 |
| contract-terminal.json | 69378bcfb5b1ceae57e9a6feee48974f9d73206a1efc5be57468312aa85d163f |
| observations.json | 32beb66ab375697d6fd16299b1587cb81f6d42b8f5fd00736b7dfc907bb7b2d8 |
| image-immutability-source-review.json | bec5b087b560370a29e57407191002b6eec5fb6f026ff4fe98e8c80021eda9ee |

Independent review receipts are retained separately: Yael's receiver-delta/pixel/audit review a015cba83c97ece33281d845bffb080a84d9c2c20a2b4f2de2fad0e1af8e44ea, and Ido's API/cache review 81b9352af15fd15d63cca1aab40830ed6ac35b2f59b816899a5233216afb63c0. They preceded execution.

## Acceptance limits

This is a local source/contract result. It does not establish a gallery speedup, real-model quality, HTTP/VPN acceptance or a device result. The retained gallery25 result remains FAIL at 12,991.34 ms against 12,000 ms until the separate combined candidate is actually measured. No safety policy, threshold, model precision, worker count, fixture order or observation guard was changed. Physical iPad acceptance stays open without a device.
