from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from local_image_filter.diagnostics.logger import DiagnosticsLogger


class DiagnosticsPrivacyAliasesTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)

    def append(self, event: dict, *, store_urls: bool = False) -> tuple[dict, dict]:
        logger = DiagnosticsLogger({"store_urls": store_urls}, self.directory)
        logger.append(event)
        rows = (self.directory / "image-filter-events.jsonl").read_text("utf-8").splitlines()
        return json.loads(rows[-1]), logger.summary()

    def test_http_header_names_are_redacted_without_losing_content_type(self) -> None:
        headers = {
            "Authorization": "SYNTHETIC_PRIVATE",
            "PROXY-AUTHORIZATION": "SYNTHETIC_PRIVATE",
            "Cookie": "SYNTHETIC_PRIVATE",
            "Set-Cookie": "SYNTHETIC_PRIVATE",
            "X-API-Key": "SYNTHETIC_PRIVATE",
            "Content-Type": "image/png",
        }
        event, _ = self.append({"metadata": {"headers": headers}})
        self.assertEqual(event["metadata"]["headers"], {"Content-Type": "image/png"})
        self.assertNotIn("SYNTHETIC_PRIVATE", json.dumps(event))

    def test_payload_aliases_are_redacted_inside_nested_lists(self) -> None:
        private = {
            "certificate_private_key": "SYNTHETIC_PRIVATE",
            "IMAGE-BYTES": "SYNTHETIC_PRIVATE",
            "Proxy_Credentials": "SYNTHETIC_PRIVATE",
            "CROPS": "SYNTHETIC_PRIVATE",
            "HoSt": "SYNTHETIC_PRIVATE",
            "QuErY": "SYNTHETIC_PRIVATE",
            " URL ": "SYNTHETIC_PRIVATE",
            "safe": {"id": 7},
        }
        event, _ = self.append({"metadata": [{"nested": private}]})
        self.assertEqual(event["metadata"], [{"nested": {"safe": {"id": 7}}}])

    def test_url_opt_in_does_not_enable_credential_or_query_logging(self) -> None:
        value = {"URL": "https://example.invalid/fixture", "Query": "SYNTHETIC_PRIVATE",
                 "Authorization": "SYNTHETIC_PRIVATE", "cookie": "SYNTHETIC_PRIVATE"}
        event, _ = self.append({"metadata": value}, store_urls=True)
        self.assertEqual(event["metadata"], {"URL": "https://example.invalid/fixture"})

    def test_module_errors_are_sanitized_in_events_and_persisted_summaries(self) -> None:
        error = {"code": "SYNTHETIC_ERROR", "api_key": "SYNTHETIC_PRIVATE",
                 "Headers": {"Cookie": "SYNTHETIC_PRIVATE", "Content-Type": "image/png"}}
        original = {"event": "imageAnalysisCompleted", "decision": {"action": "replace"},
                    "modules": {"synthetic": {"status": "failed", "durationMs": 2, "error": error}}}
        before = copy.deepcopy(original)
        event, summary = self.append(original)
        expected = {"code": "SYNTHETIC_ERROR", "Headers": {"Content-Type": "image/png"}}
        self.assertEqual(event["modules"]["synthetic"]["error"], expected)
        self.assertEqual(summary["lastErrorByModule"]["synthetic"], expected)
        self.assertEqual(json.loads((self.directory / "image-filter-summary.json").read_text("utf-8"))
                         ["lastErrorByModule"]["synthetic"], expected)
        self.assertEqual(original, before)
        self.assertEqual(summary["totalReplaced"], 1)

    def test_operational_metadata_and_non_private_key_spellings_are_preserved(self) -> None:
        metadata = {"eventId": "fixture-1", "durationMs": 2, "queryCount": 3,
                    "hostStatus": "ready", "imageDimensions": [20, 30],
                    "providerSelection": {"synthetic": ["CPUExecutionProvider"]}}
        before = copy.deepcopy(metadata)
        event, _ = self.append({"metadata": metadata})
        self.assertEqual(event["metadata"], before)
        self.assertEqual(metadata, before)

    def test_legacy_summary_private_fields_do_not_return_or_propagate(self) -> None:
        summary_path = self.directory / "image-filter-summary.json"
        legacy = {"totalInspected": 3, "lastErrorByModule": {
            "synthetic": {"code": "OLD_ERROR", "Authorization": "SYNTHETIC_PRIVATE"}}}
        summary_path.write_text(json.dumps(legacy), encoding="utf-8")
        logger = DiagnosticsLogger({}, self.directory)
        self.assertEqual(logger.summary()["lastErrorByModule"]["synthetic"], {"code": "OLD_ERROR"})
        self.assertEqual(json.loads(summary_path.read_text("utf-8")), legacy,
                         "Reading a summary must not rewrite the historical file")
        logger.append({"event": "imageAnalysisCacheHit"})
        current = json.loads(summary_path.read_text("utf-8"))
        self.assertEqual(current["lastErrorByModule"]["synthetic"], {"code": "OLD_ERROR"})
        self.assertEqual(current["totalInspected"], 3)
        self.assertEqual(current["cacheHits"], 1)


if __name__ == "__main__":
    unittest.main()
