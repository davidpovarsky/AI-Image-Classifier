# AnalysisCache memory TTL validation

## Change and scope

The in-process memory tier previously returned a remembered analysis without checking its creation timestamp. SQLite enforced `now - created_at > ttl_seconds`, but a frequently accessed memory entry could remain usable indefinitely.

The memory tier now remembers the original creation time alongside each `CacheEntry`. It applies the same inclusive expiry boundary as SQLite. Expired memory entries are dropped and SQLite is consulted again, because another cache instance may have refreshed the same key. Promoting an existing SQLite row preserves its original creation time.

Public response and decision objects, SQLite schema, namespace and policy/model fingerprints, TTL configuration, memory capacity and LRU ordering remain unchanged. This is a correctness fix; no request-latency or gallery-performance improvement is claimed.

## Focused regression

A deterministic standard-library unittest harness uses temporary SQLite files and a controlled clock. The same eight tests ran against the exact `e330cd2ede9b5a27bb1d15b5a009d2e7d961df73` cache module and this candidate. Results:

| Case | Original | Candidate |
| --- | --- | --- |
| Memory hit at inclusive TTL boundary, then expiry | FAIL | PASS |
| SQLite promotion retains original creation time | FAIL | PASS |
| Repeated memory hits do not extend lifetime | FAIL | PASS |
| Expired memory sees another writer's fresh SQLite entry | FAIL | PASS |
| Zero TTL expires after the current integer second | FAIL | PASS |
| Decreasing the configured TTL affects memory hits | FAIL | PASS |
| Expiry of one key preserves another fresh key | FAIL | PASS |
| LRU, SQLite fallback, namespace isolation and clear | PASS | PASS |

Total: original 7 failures / 1 pass; candidate 8 passes, no errors or skips. The runner asserts the exact expected original failures, successful candidate results and unchanged 42 file bindings. No model imports, constructors or inference were used.

The repository test is self-contained and uses the production cache by default. It can run with the source path available, for example `PYTHONPATH=CrossPlatformImageFilter/src python -m unittest discover -s CrossPlatformImageFilter/tests/unit -p test_analysis_cache_ttl.py`.

## Evidence and execution limits

Execution on 2026-12-14, 00:15:12–00:15:13 UTC, SentinelX job `job_3a9e414a27da`, Python 3.12.3. The inherited no-model runner used CPU quota 50%, 512 MiB memory, swap 0, 32 tasks, private network, read-only system paths, 80-second unit and 90-second whole deadlines. Original disk, available-memory and memory-pressure preflight floors were preserved. The unit exited 0 and its cgroup was absent after completion. Recorded cgroup memory peak: 31,309,824 bytes; OOM events: 0.

Evidence root: `/mnt/development/projects/agent-evidence/pureline-yael-cache-ttl-449e7f70-20261214`.

| Artifact | SHA-256 |
| --- | --- |
| contract-plan.json | 2fab8a089d5b61b6500773195e6d8fca9fa777311c3a04730e78ad4ecc3ba32e |
| contract-terminal.json | 6828a9f7496702a2d4b9d813a7e2fef9f2d6d06e1e8515fb442c7f16205f7b2c |
| contract-receipt.json | 4798ffce6a023ceccfaa8d2fb0ec1b0cbaf25430ebd81467d68ab6cba1890f01 |
| baseline.log | 47867cea205732bac608a96aa76c152bcc4ecad46b79da38e791dfaa44ad955e |
| candidate.log | 61108c5ec75ec2380aab7a591d2192d2984691cb90cfb93de445f75fe518cf75 |
| src/local_image_filter/cache/store.py | f1a103e30c5c1ab683eb3fc6b69727468d8d95bcadf30b200fedbeb61b4a66ec |
| tests/unit/test_analysis_cache_ttl.py | c7c67d4b789a05404ccd9c6806516084c2e84c20a6f8569fa5a54fe28416c89b |

The cache source remains independently selectable from the CLIP preprocessing change. Previous decoder/decode-reuse evidence is reused, not rerun. Combined FIRST10 remains its previously observed FAIL (8,483.85 / 5,500 ms), the original 25-image gallery remains FAIL (12,991.34 / 12,000 ms), and later combined tiers remain NOT_RUN. No production pin, deployed runtime, model, threshold or release changed.
