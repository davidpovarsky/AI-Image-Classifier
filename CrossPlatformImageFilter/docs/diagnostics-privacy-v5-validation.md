# Diagnostic privacy and platform validation — V5

14 December 2026. Erez, with independent review and Windows execution by Yael.

## Defect and correction

The logger compared private field names exactly. Normal HTTP spelling such as `Authorization` and `Cookie`, and snake_case or hyphenated spellings of private payload fields, could therefore remain in the event and error summary.

Only the comparison of known private keys is now normalized: surrounding whitespace, letter case, hyphens and underscores. Safe output field names and values are preserved. The deny list explicitly includes standard authorization, cookie and API-key header names. The existing URL opt-in applies only to the URL field; it does not enable query or credential logging.

Loaded summaries are scrubbed in memory as well. A read does not rewrite the historical file. The next ordinary append writes a sanitized current summary while retaining the counters and safe error codes. Existing JSONL files and backups are not rewritten or removed.

This is key-based redaction. It is not a detector for sensitive content embedded under arbitrary unrelated keys or in free-text messages; callers must continue to emit the documented operational schema.

## Evidence

The new API-level tests append synthetic events and inspect both JSONL and persisted summaries. They cover nested lists, HTTP headers, private payload aliases, URL opt-in, safe metadata, input immutability, legacy summaries and preservation of accumulated counters.

- Before the change, the first five new tests produced **4 FAIL / 1 PASS** on source `9dade2e13dd7416a66343d5a29fb0cab4fbc034e`.
- The additional legacy-summary test failed before the summary-read correction.
- The final candidate passed **15/15** on each platform below: all 9 original concurrency/rotation/privacy tests plus 6 new privacy tests. No failures, errors or skips.
- An initial local command omitted PYTHONPATH and failed import before executing tests. It is retained as a launcher error, not a product baseline.

| Platform | Python | Result | Measured test/body duration |
| --- | --- | --- | --- |
| Linux | 3.12 | 15/15 PASS | 0.510 s unittest |
| macOS 27.2.1, Apple M4 | 3.12.16 | 15/15 PASS | 0.736 s unittest |
| Windows 11, AMD64 | 3.12.5 | 15/15 PASS | 11.0144 s instrumented body |

The original nine tests were also executed separately on macOS and Windows before this privacy change, on the unchanged V4 logger. Those earlier receipts remain separate; they are not reused as the candidate result.

Every run used Python `-S`, synthetic events, temporary directories and local cooperating processes. The original 2/3/4-process checks verify 48/72/96 event identities and shared counters; the thread check verifies 96 events. No model or proxy imports, provider traffic, VPN operations, installation or permission changes were needed. Windows ran under the existing SentinelX service identity on its local filesystem; it does not establish an interactive-user deployment or cross-user locking contract.

## Exact source and logs

The source was tested before the commit was written, so the original receipts use the base commit plus file hashes. The commit-bound delivery verifies those bytes again; the receipts are not rewritten.

| File | SHA-256 |
| --- | --- |
| Candidate logger.py | 0247e0fc105c2466108c5a9f57ad497a210d2414fb6dbab6dd2c0be9f59327be |
| New privacy test | 0afd262eef5b26a21cd39fa4a1ccbcdebc02c59066240a9b1f45d57e03c78500 |
| Unchanged original concurrency test | 9711b623ca6afae64e506a08795d97f76b9ba404509b910f091dac5cb524eecb |
| macOS candidate log | 6bc7b7bd0451cb07051d28cf15182dadaf53e30bd6a029823d8a81fd997fc162 |
| Windows candidate log | 3ca69bca134fa05639f84ae7ef62a614f1d0eac1a3655b98398078fc7974e30d |
| Windows candidate receipt | b31c724d9600d6a760997afe9b0b77cab97b8530673388e9f738d8eb73afd9af |

The change does not alter lock acquisition, file rotation, model inputs, filtering policy, thresholds, device memory budgets or production settings. Physical-device, full-pipeline, crash-transaction and network-filesystem acceptance remain separate.

