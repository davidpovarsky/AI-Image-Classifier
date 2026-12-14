from __future__ import annotations

import json
import multiprocessing
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import Any

from local_image_filter.diagnostics.logger import DiagnosticsLogger

EVENTS_PER_WORKER = 24


def _event(worker: int, index: int) -> dict[str, Any]:
    return {
        "event": "imageAnalysisCacheHit" if index % 4 == 3 else "imageAnalysisCompleted",
        "eventId": f"{worker}:{index}",
        "decision": {"action": ("allow", "blur", "replace")[index % 3]},
        "modules": {
            "synthetic": {
                "durationMs": index + 1,
                "status": "failed" if index % 8 == 0 else "completed",
                "error": {"code": "synthetic-error", "url": "PRIVATE-TEST-URL"},
            }
        },
        "providerSelection": {"synthetic": ["TestProvider"]},
        "url": "PRIVATE-TEST-URL",
        "imageBytes": "PRIVATE-TEST-BYTES",
        "metadata": {"host": "PRIVATE-TEST-HOST", "keep": [{"cookies": "PRIVATE", "ok": 1}]},
    }


def _writer(directory: str, worker: int, barrier: Any) -> None:
    # Initialization before the barrier is the ordinary overlapping-runtime case.
    logger = DiagnosticsLogger({}, Path(directory))
    barrier.wait(timeout=20)
    errors = []
    for index in range(EVENTS_PER_WORKER):
        try:
            logger.append(_event(worker, index))
        except Exception as error:
            errors.append({"index": index, "type": type(error).__name__, "error": str(error)})
    receipt = {
        "pid": os.getpid(),
        "errors": errors,
        "modelModules": sorted(
            name for name in sys.modules
            if name.split(".")[0] in {"onnxruntime", "torch", "numpy", "mitmproxy", "PIL"}
        ),
    }
    (Path(directory) / f"worker-{worker}.json").write_text(json.dumps(receipt), encoding="utf-8")


def _threaded_writers(directory: str, count: int) -> None:
    # Keep the dependency guard about diagnostics, not modules imported by the
    # parent test collector. The writers still contend in one process.
    barrier = threading.Barrier(count)
    threads = [
        threading.Thread(target=_writer, args=(directory, index, barrier))
        for index in range(count)
    ]
    for thread in threads:
        thread.start()
    deadline = time.monotonic() + 20
    for thread in threads:
        thread.join(max(0, deadline - time.monotonic()))
    if any(thread.is_alive() for thread in threads):
        raise RuntimeError("Diagnostics writer thread did not finish")


class DiagnosticsLoggerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name) / "diagnostics"
        self.observations: dict[str, Any] = {}

    def _verify_shared_directory(self, workers: int, observer: DiagnosticsLogger) -> None:
        path = self.directory / "image-filter-events.jsonl"
        raw = path.read_text(encoding="utf-8")
        events = [json.loads(line) for line in raw.splitlines()]
        summary = json.loads((self.directory / "image-filter-summary.json").read_text("utf-8"))
        receipts = [
            json.loads((self.directory / f"worker-{worker}.json").read_text("utf-8"))
            for worker in range(workers)
        ]
        expected_ids = {f"{worker}:{index}" for worker in range(workers) for index in range(EVENTS_PER_WORKER)}
        expected = {
            "totalInspected": 18 * workers,
            "totalAllowed": 6 * workers,
            "totalBlurred": 6 * workers,
            "totalReplaced": 6 * workers,
            "cacheHits": 6 * workers,
            "cacheHitRate": 0.25,
            "moduleDurations": {"synthetic": {"totalMs": 216 * workers, "count": 18 * workers, "averageMs": 12.0}},
            "moduleFailureCounts": {"synthetic": 3 * workers},
            "lastErrorByModule": {"synthetic": {"code": "synthetic-error"}},
            "providerSelection": {"synthetic": ["TestProvider"]},
        }
        actual_summary = {key: summary.get(key) for key in expected}
        observed = observer.summary()
        actual_observer = {key: observed.get(key) for key in expected}
        violations = []
        if len(events) != EVENTS_PER_WORKER * workers or {e["eventId"] for e in events} != expected_ids:
            violations.append("event rows or identities differ")
        if any(receipt["errors"] for receipt in receipts):
            violations.append("append raised")
        if actual_summary != expected:
            violations.append("persisted summary differs")
        if actual_observer != expected:
            violations.append("existing observer summary differs")
        if "PRIVATE" in raw or "PRIVATE" in json.dumps(summary):
            violations.append("private fields persisted")
        if any(receipt["modelModules"] for receipt in receipts):
            violations.append("model module imported")
        self.observations = {
            "workers": workers, "eventCount": len(events), "expectedEventCount": EVENTS_PER_WORKER * workers,
            "expectedSummary": expected, "persistedSummary": actual_summary,
            "observerSummary": actual_observer, "workerReceipts": receipts,
            "violations": violations,
        }
        self.assertEqual(violations, [], json.dumps(self.observations, sort_keys=True))

    def _multiprocess(self, count: int) -> None:
        observer = DiagnosticsLogger({}, self.directory)
        context = multiprocessing.get_context("spawn")
        barrier = context.Barrier(count)
        processes = [
            context.Process(target=_writer, args=(str(self.directory), index, barrier))
            for index in range(count)
        ]
        try:
            for process in processes:
                process.start()
            deadline = time.monotonic() + 30
            for process in processes:
                process.join(max(0, deadline - time.monotonic()))
            self.assertEqual([process.exitcode for process in processes], [0] * count)
            self.assertEqual(len({process.pid for process in processes}), count)
            self._verify_shared_directory(count, observer)
        finally:
            for process in processes:
                if process.is_alive():
                    process.terminate()
                if process.pid is not None:
                    process.join(timeout=2)
                    process.close()

    def test_two_processes_share_events_and_summary(self) -> None:
        self._multiprocess(2)

    def test_three_processes_share_events_and_summary(self) -> None:
        self._multiprocess(3)

    def test_four_processes_share_events_and_summary(self) -> None:
        self._multiprocess(4)

    def test_multiple_threaded_instances_share_events_and_summary(self) -> None:
        observer = DiagnosticsLogger({}, self.directory)
        context = multiprocessing.get_context("spawn")
        process = context.Process(target=_threaded_writers, args=(str(self.directory), 4))
        try:
            process.start()
            process.join(timeout=30)
            self.assertEqual(process.exitcode, 0)
            self._verify_shared_directory(4, observer)
            self.assertEqual(
                {receipt["pid"] for receipt in self.observations["workerReceipts"]},
                {process.pid},
            )
        finally:
            if process.is_alive():
                process.terminate()
            if process.pid is not None:
                process.join(timeout=2)
                process.close()

    def test_rotation_keeps_one_previous_file_and_accumulated_summary(self) -> None:
        loggers = [DiagnosticsLogger({"max_jsonl_bytes": 1}, self.directory) for _ in range(2)]
        for index in range(6):
            loggers[index % 2].append({"event": "imageAnalysisCompleted", "eventId": index, "decision": {"action": "allow"}})
        active = [json.loads(line) for line in (self.directory / "image-filter-events.jsonl").read_text("utf-8").splitlines()]
        previous = [json.loads(line) for line in (self.directory / "image-filter-events.1.jsonl").read_text("utf-8").splitlines()]
        self.assertEqual([event["eventId"] for event in previous + active], [4, 5])
        self.assertEqual(loggers[0].summary()["totalInspected"], 6)
        self.assertEqual(loggers[1].summary()["totalAllowed"], 6)
        self.assertEqual(len(list(self.directory.glob("image-filter-events*.jsonl"))), 2)

    def test_disabled_logger_does_not_create_files(self) -> None:
        logger = DiagnosticsLogger({"enabled": False}, self.directory)
        logger.append({"event": "imageAnalysisCompleted", "unserializable": object()})
        self.assertEqual(logger.summary()["totalInspected"], 0)
        self.assertFalse(self.directory.exists())

    def test_privacy_scrubbing_and_summary_copy(self) -> None:
        logger = DiagnosticsLogger({}, self.directory)
        event = _event(0, 0)
        original = json.dumps(event, sort_keys=True)
        logger.append(event)
        self.assertEqual(json.dumps(event, sort_keys=True), original)
        raw = (self.directory / "image-filter-events.jsonl").read_text("utf-8")
        self.assertNotIn("PRIVATE", raw)
        self.assertEqual(json.loads(raw)["metadata"], {"keep": [{"ok": 1}]})
        snapshot = logger.summary()
        snapshot["moduleDurations"]["synthetic"]["count"] = 999
        self.assertEqual(logger.summary()["moduleDurations"]["synthetic"]["count"], 1)
        self.assertEqual(logger.summary()["lastErrorByModule"], {"synthetic": {"code": "synthetic-error"}})

    def test_existing_url_option_does_not_retain_other_private_fields(self) -> None:
        logger = DiagnosticsLogger({"store_urls": True}, self.directory)
        logger.append({"event": "test", "url": "synthetic://example", "host": "PRIVATE", "cookies": "PRIVATE"})
        event = json.loads((self.directory / "image-filter-events.jsonl").read_text("utf-8"))
        self.assertEqual(event["url"], "synthetic://example")
        self.assertNotIn("host", event)
        self.assertNotIn("cookies", event)

    def test_existing_summary_and_invalid_json_recovery(self) -> None:
        self.directory.mkdir()
        path = self.directory / "image-filter-summary.json"
        path.write_text(json.dumps({"totalInspected": 10, "totalAllowed": 10, "extension": {"keep": True}}), encoding="utf-8")
        logger = DiagnosticsLogger({}, self.directory)
        logger.append({"event": "imageAnalysisCompleted", "decision": {"action": "allow"}})
        self.assertEqual(logger.summary()["totalAllowed"], 11)
        self.assertEqual(logger.summary()["extension"], {"keep": True})
        path.write_text("invalid-json", encoding="utf-8")
        recovered = DiagnosticsLogger({}, self.directory)
        recovered.append({"event": "imageAnalysisCacheHit"})
        self.assertEqual(recovered.summary()["cacheHits"], 1)
        self.assertEqual(recovered.summary()["totalInspected"], 0)


if __name__ == "__main__":
    unittest.main()
