# Diagnostics schema

Diagnostics are rotating JSONL plus an atomically replaced `image-filter-summary.json`.
They contain decisions and timings, not content. URL/host/request/header-like
keys are recursively redacted, even when nested. Image bytes, crops, prompt
inputs, and model tensors are never persisted.

Known private keys are matched without case, underscore or hyphen differences;
HTTP authorization, cookie and API-key headers are included. Safe field names
and values remain unchanged. Existing summary values are sanitized in memory
before being returned or carried into an ordinary update; reading alone does
not rewrite saved evidence. Historical JSONL files are left intact.

An event can include:

```json
{
  "timestamp": "RFC3339 UTC",
  "contentHash": "SHA-256",
  "decision": "allow|blur|replace|error",
  "cacheHit": false,
  "providers": {"person": "CPUExecutionProvider"},
  "moduleDurationsMs": {"personDetection": 12.5},
  "moduleFailures": {"nudeNetFullImage": "message"},
  "outputFormat": "PNG"
}
```

The summary aggregates total processed/allowed/blurred/replaced/errors, cache
hit rate, average duration per module, failure counts, provider selection, and
the last sanitized error per module. It is operational evidence, not a record
of browsed URLs.

```bash
local-image-filter diagnostics summary --config config/default.toml
```

Rotation is controlled by `diagnostics.max_jsonl_bytes`. Setting
`diagnostics.enabled=false` disables event writes. `store_urls`,
`store_image_bytes`, and `store_crops` must remain false.

## Shared directory

Loggers using the same directory coordinate with a persistent `image-filter.lock`
file. Under that lock each append reloads the latest summary, rotates/appends the
JSONL file and atomically replaces the summary through a unique temporary file.
`summary()` also reloads it, so an existing observer sees completed writes from
other cooperating instances. Disabled loggers create no directory or lock file.

Use a local filesystem and the same user/locking protocol for all writers. Do not
remove the lock file while loggers may be active or mix older unlocked writers
in that directory. Linux/macOS use `fcntl.flock`; Windows uses
`msvcrt.locking` (up to ten one-second lock attempts before an error). Windows and
macOS execution were unverified by that original Linux comparison. The V5
follow-up passed the original nine cases on both, followed by all 15 current
concurrency and privacy cases on Linux, macOS and Windows; see
[V5 privacy and platform validation](diagnostics-privacy-v5-validation.md). Network filesystems
need their own locking validation. An event append and its summary update are
not a single crash-durable transaction; previous lost counters are not rebuilt.
See [focused concurrency validation](diagnostics-concurrency-validation.md).
