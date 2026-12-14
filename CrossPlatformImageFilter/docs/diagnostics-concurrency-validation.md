# Shared-directory diagnostics validation — 2026-12-14

## Change and scope

The DiagnosticsLogger on base `866874b4d5901d85d2e6dd52534d5de8f4b31819` used one thread lock per object, loaded the aggregate once at construction, and shared one fixed summary temporary filename. The runtime factory creates loggers from `diagnostics.directory`; its default is enabled and a common per-user directory. Overlapping instances could overwrite another writer's totals and collide during summary replacement.

The candidate holds an operating-system file lock on a stable, separate `image-filter.lock` for construction reads, append operations and summary refreshes. It reloads the current aggregate while locked, then serializes event rotation, append and aggregate replacement. The replacement uses a unique temporary file in the same directory, closes it before replacement, and removes it on failure. The existing per-instance thread lock, public constructor/append/summary API, private-field scrubber, counter formulas, rotation threshold and disabled behavior are retained. No dependency was added.

This directly fixes a diagnostics shared-state defect under QL-13-PARALLEL. It does not establish gallery50 performance, full-runtime parallel capacity, native application acceptance or VPN behavior. The independent AnalysisCache TTL commit `0764cf03f136dd6fcd5b9fddec0226e18c455cd6` is not incorporated into this branch.

## Exact focused comparison

The same frozen standard-library unittest file was run once against each source. Each multiprocessing case uses real `spawn` processes, constructs each logger before an ordinary barrier, and appends 24 synthetic events per worker. There is no injection into the logger lock or artificial pause inside its implementation. Real worker PIDs, returned exceptions, JSONL event identities and exact persisted/public-summary counters are recorded.

| Case | Baseline | Candidate |
| --- | --- | --- |
| 2 processes / 48 rows | 18 inspected instead of 36; 6 hits instead of 12; 3 temporary-file exceptions | 36 inspected, 12 hits, 48 distinct rows, no exception |
| 3 processes / 72 rows | 18 inspected instead of 54; 6 hits instead of 18; 1 temporary-file exception | 54 inspected, 18 hits, 72 distinct rows, no exception |
| 4 processes / 96 rows | 18 inspected instead of 72; 6 hits instead of 24; 1 temporary-file exception | 72 inspected, 24 hits, 96 distinct rows, no exception |
| 4 threaded instances | Lost aggregate updates and 3 temporary-file exceptions | Exact rows, counters and refreshed observer; no exception |
| Rotation across two instances | Aggregate counter assertion failed | One previous file retained and all six decisions counted |
| Disabled, privacy/deep copy, existing URL option, saved/invalid summary | 4 PASS | 4 PASS |

The shared-writer cases also assert decision totals, cache-hit rate, module duration count/total/average, failure count, sanitized last error, provider selection and an observer created before the writers. All original input events remain synthetic. The privacy assertions cover the existing scrubber's fields and nested containers; this is not a new privacy policy.

Baseline: **5 FAIL / 4 PASS**, 0 errors or skips, body **3.186145 s**.
Candidate: **9 PASS**, 0 failures/errors/skips, body **3.241837 s**.

Both ran on Linux x86_64 with Python 3.12, as user ubuntu, without site packages, model/proxy imports or network operations. Each separate systemd unit enforced CPU 50% on core 2, RAM 512 MiB, swap 0, private network, read-only source and 120 seconds. Baseline peak memory was 68,005,888 B; candidate peak was 67,211,264 B. Observed memory events showed no max/OOM activity and swap usage was zero. All source/test/controller bindings remained unchanged. Both units returned to inactive/MainPID0, their cgroups disappeared and no observed owned process survived. Baseline application/test failure is retained; the controller's successful return only means evidence/cleanup completed.

| Evidence | Job / SHA-256 |
| --- | --- |
| Baseline job | `job_37686125fc65`, actual 01:25:29.138–01:25:32.776 UTC |
| Candidate job | `job_bfaa9beb0fae`, actual 01:27:10.897–01:27:14.541 UTC |
| Baseline logger | `6ed3e347458c5d20ad2c1fc360a766ecfd77cafe083b078e378536cc6ebac892` |
| Candidate logger | `cf95b438b3eee8aa995ad090c9cba30d845298e6000e8b3e3ef215c18c9277b7` |
| Shared test file | `9711b623ca6afae64e506a08795d97f76b9ba404509b910f091dac5cb524eecb` |
| Baseline result | `7554f068fad1ddbc7d43d5488352f924cf97f9ab9dbf4f144e6f100d37cf1abb` |
| Candidate result | `66ec80549a724d81f16868f969d989fd0d389e1e3b1944b06b64e5990d2cf5b3` |
| Baseline terminal | `f91393df697d271108c6a01804d7999d5780caf514b922bea4002699c3bb966a` |
| Candidate terminal | `e6e9ffda79ff2c977ff733296c35dd4f18a4575408b890d4e1f13f8ec1ce14e5` |

Full receipts and immutable baseline/candidate results are under:
`/mnt/development/projects/agent-evidence/pureline-noam-diagnostics-v4-449e7f70-20261214`.
The source patch is `candidate/source.patch` (SHA-256 `605aaf9855a87a024770406989ce459d87ab201fcf7aabff9459d9ef77da5ddb`).
The coordinator independently reviewed the exact candidate logger, source patch and shared test fixture and found no issue in this scope. No additional full-suite, CI, model or device run was performed.

## Platform and durability limits

- The contract is for cooperating writers using this locking protocol, under the same user, on a local filesystem with operating-system file locking and atomic rename support. Do not mix old/new writers in one directory. Do not remove or replace the lock file while any logger can be active. Network/distributed filesystems require separate validation.
- Linux uses `fcntl.flock`; macOS takes the same Unix API path. Windows uses `msvcrt.locking` for byte 0 of the stable lock file. The Python and Microsoft documentation explicitly permit a range beyond EOF. Windows `LK_LOCK` retries at one-second intervals up to ten attempts, then raises `OSError` on contention; errors are not silently ignored.
- **Windows and macOS execution are NOT_RUN.** This Linux result is not platform acceptance.
- Each summary replacement is atomic, but the JSONL append and summary replacement are separate filesystem operations. This change does **not** provide a crash-durable transaction spanning both files or repair earlier lost counters. Rotation still retains only one prior JSONL file. Invalid/missing summary handling retains the existing behavior.
- The two measured body durations are test-run observations, not a performance benchmark or evidence that gallery50 is fixed.

Primary API references: [Python fcntl](https://docs.python.org/3.12/library/fcntl.html), [Python msvcrt](https://docs.python.org/3.12/library/msvcrt.html), [Microsoft _locking](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/locking?view=msvc-170).

To run the focused source tests in an already provisioned development environment:

```bash
cd CrossPlatformImageFilter
PYTHONPATH=src python -S tests/unit/test_diagnostics_logger.py
```
