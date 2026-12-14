from __future__ import annotations

import json
import os
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PRIVATE_KEYS = {
    "apiKey",
    "authorization",
    "certificatePrivateKey",
    "cookie",
    "cookies",
    "crops",
    "host",
    "imageBytes",
    "proxyCredentials",
    "proxy-authorization",
    "query",
    "set-cookie",
    "url",
    "x-api-key",
}


def _normalized_private_key(key: str) -> str:
    # Headers use case-insensitive names; event producers also use camelCase,
    # snake_case and hyphens for the same private fields. Preserve output keys.
    return key.strip().replace("-", "").replace("_", "").casefold()


_NORMALIZED_PRIVATE_KEYS = frozenset(_normalized_private_key(key) for key in PRIVATE_KEYS)


def _is_private_key(key: Any, *, store_urls: bool) -> bool:
    if not isinstance(key, str):
        return False
    normalized = _normalized_private_key(key)
    return normalized in _NORMALIZED_PRIVATE_KEYS and not (store_urls and normalized == "url")


def _scrub(value: Any, *, store_urls: bool) -> Any:
    if isinstance(value, dict):
        return {
            key: _scrub(item, store_urls=store_urls)
            for key, item in value.items()
            if not _is_private_key(key, store_urls=store_urls)
        }
    if isinstance(value, list):
        return [_scrub(item, store_urls=store_urls) for item in value]
    return value


class DiagnosticsLogger:
    def __init__(self, config: dict[str, Any], directory: Path) -> None:
        self.enabled = bool(config.get("enabled", True))
        self.directory = directory
        self.max_jsonl_bytes = int(config.get("max_jsonl_bytes", 25_000_000))
        self.store_urls = bool(config.get("store_urls", False))
        self._lock = threading.Lock()
        self._summary: dict[str, Any] = {
            "totalInspected": 0,
            "totalAllowed": 0,
            "totalBlurred": 0,
            "totalReplaced": 0,
            "cacheHits": 0,
            "moduleDurations": {},
            "moduleFailureCounts": {},
            "providerSelection": {},
            "lastErrorByModule": {},
        }
        if self.enabled:
            directory.mkdir(parents=True, exist_ok=True)
            with self._directory_lock():
                self._read_summary()

    @contextmanager
    def _directory_lock(self) -> Iterator[None]:
        # Keep this separate lock file: event rotation and summary replacement
        # change their inodes. Never remove it while loggers may be running.
        with (self.directory / "image-filter.lock").open("a+b") as stream:
            if os.name == "nt":
                import msvcrt

                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                if os.name == "nt":
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(stream.fileno(), fcntl.LOCK_UN)

    def _read_summary(self) -> None:
        summary_path = self.directory / "image-filter-summary.json"
        if summary_path.is_file():
            try:
                loaded = json.loads(summary_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    # Do not expose or carry old private aliases into the next
                    # summary update. Reading alone leaves the saved file intact.
                    self._summary.update(_scrub(loaded, store_urls=self.store_urls))
            except (OSError, json.JSONDecodeError):
                pass

    def append(self, event: dict[str, Any]) -> None:
        if not self.enabled:
            return
        safe = _scrub(dict(event), store_urls=self.store_urls)
        safe.setdefault("timestamp", datetime.now(UTC).isoformat())
        path = self.directory / "image-filter-events.jsonl"
        with self._lock, self._directory_lock():
            self._read_summary()
            if path.exists() and path.stat().st_size >= self.max_jsonl_bytes:
                rotated = self.directory / "image-filter-events.1.jsonl"
                if rotated.exists():
                    rotated.unlink()
                os.replace(path, rotated)
            with path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(safe, ensure_ascii=False, separators=(",", ":")) + "\n")
            self._update_summary(safe)
            self._write_summary()

    def _update_summary(self, event: dict[str, Any]) -> None:
        if event.get("event") == "imageAnalysisCacheHit":
            self._summary["cacheHits"] = int(self._summary.get("cacheHits", 0)) + 1
            return
        if event.get("event") != "imageAnalysisCompleted":
            return
        self._summary["totalInspected"] = int(self._summary.get("totalInspected", 0)) + 1
        decision = event.get("decision", {})
        action_value = decision.get("action") if isinstance(decision, dict) else None
        action = action_value if isinstance(action_value, str) else ""
        action_key = {
            "allow": "totalAllowed",
            "blur": "totalBlurred",
            "replace": "totalReplaced",
        }.get(action)
        if action_key:
            self._summary[action_key] = int(self._summary.get(action_key, 0)) + 1
        modules = event.get("modules", {})
        if isinstance(modules, dict):
            durations = self._summary.setdefault("moduleDurations", {})
            failures = self._summary.setdefault("moduleFailureCounts", {})
            last_errors = self._summary.setdefault("lastErrorByModule", {})
            for name, report in modules.items():
                if not isinstance(report, dict):
                    continue
                duration = int(report.get("durationMs", 0))
                item = durations.setdefault(name, {"totalMs": 0, "count": 0})
                item["totalMs"] = int(item.get("totalMs", 0)) + duration
                item["count"] = int(item.get("count", 0)) + 1
                item["averageMs"] = round(item["totalMs"] / item["count"], 2)
                if report.get("status") == "failed":
                    failures[name] = int(failures.get(name, 0)) + 1
                    last_errors[name] = report.get("error")
        providers = event.get("providerSelection")
        if isinstance(providers, dict):
            self._summary["providerSelection"] = providers

    def _write_summary(self) -> None:
        total = int(self._summary.get("totalInspected", 0))
        hits = int(self._summary.get("cacheHits", 0))
        self._summary["cacheHitRate"] = round(hits / (total + hits), 4) if total + hits else 0.0
        self._summary["updatedAt"] = datetime.now(UTC).isoformat()
        path = self.directory / "image-filter-summary.json"
        descriptor, name = tempfile.mkstemp(
            prefix="image-filter-summary.", suffix=".tmp", dir=self.directory
        )
        temporary = Path(name)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write(
                    json.dumps(self._summary, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
                )
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    def summary(self) -> dict[str, Any]:
        with self._lock:
            if self.enabled:
                with self._directory_lock():
                    self._read_summary()
            return json.loads(json.dumps(self._summary))
