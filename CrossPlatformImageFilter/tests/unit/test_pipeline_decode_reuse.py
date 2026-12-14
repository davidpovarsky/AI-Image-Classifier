"""Decode-reuse contracts with synthetic images and model-free test doubles.

Normal tests exercise the current pipeline. A frozen validation run may set
PURELINE_BASELINE_SERVICE to compare the exact pre-change service source too.
"""
from __future__ import annotations

import copy
import gc
import hashlib
import importlib.util
import inspect
import io
import json
import os
import sys
import tomllib
import types
import uuid
import weakref
from contextlib import contextmanager
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

import pytest
from PIL import Image

from local_image_filter.cache.store import AnalysisCache
from local_image_filter.domain.models import (
    BoundingBox, FilterAction, FilterDecision, PersonClassification, PersonDetection,
)
from local_image_filter.image import decode as image_decode
from local_image_filter.pipeline import service

ACTIONS = tuple(FilterAction)
FORMATS = ("png", "jpeg-exif", "webp", "downscale", "tiny")
OBSERVATIONS: dict[str, object] = {}


@pytest.fixture(scope="module")
def baseline():
    path = os.environ.get("PURELINE_BASELINE_SERVICE")
    if not path:
        return None
    name = "local_image_filter.pipeline._decode_reuse_baseline"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def encoded(kind="png", variant=0):
    size = (131, 97) if kind == "downscale" else ((7, 9) if kind == "tiny" else (53, 37))
    image = Image.new("RGB", size)
    image.putdata([
        ((x * 13 + variant * 31) % 256, (y * 17 + variant * 29) % 256,
         (x * 3 + y * 7 + variant * 19) % 256)
        for y in range(size[1]) for x in range(size[0])
    ])
    stream = io.BytesIO()
    if kind == "jpeg-exif":
        exif = image.getexif()
        exif[274] = 6
        image.save(stream, "JPEG", exif=exif, quality=91)
        mime = "image/jpeg"
    elif kind == "webp":
        image.save(stream, "WEBP", lossless=True)
        mime = "image/webp"
    else:
        image.save(stream, "PNG")
        mime = "image/png"
    return stream.getvalue(), mime


def animated():
    stream = io.BytesIO()
    first = Image.new("RGB", (16, 16), "red")
    second = Image.new("RGB", (16, 16), "blue")
    first.save(stream, "GIF", save_all=True, append_images=[second], duration=10)
    return stream.getvalue(), "image/gif"


def json_ready(value):
    if isinstance(value, bytes):
        return {"bytes_hex": value.hex()}
    if isinstance(value, dict):
        return {str(k): json_ready(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(v) for v in value]
    return value


class Harness:
    def __init__(self, module, directory, action, fault=None):
        self.module, self.action, self.fault = module, action, fault
        self.events, self.logs, self.refs, self.reuse_at_rewrite = [], [], [], []
        self.clock_calls = self.uuid_calls = self.decode_calls = 0
        self.nested = None
        self.nesting = False
        settings = tomllib.loads(
            (Path(service.__file__).resolve().parents[1] / "resources/default.toml").read_text()
        )
        settings["processing"]["maximum_dimension"] = 64
        settings["processing"]["maximum_total_pixels"] = 4096
        self.settings = settings
        owner = self

        class Cache(AnalysisCache):
            def get(self, content_hash):
                owner.events.append(("cache.get", content_hash))
                return super().get(content_hash)

            def put(self, content_hash, response, decision):
                owner.events.append(("cache.put", content_hash))
                if owner.fault == "cache":
                    raise RuntimeError("synthetic cache failure")
                return super().put(content_hash, response, decision)

        class Diagnostics:
            def append(self, event):
                owner.events.append(("diagnostic", event["event"]))
                if owner.fault == "diagnostics":
                    raise RuntimeError("synthetic diagnostics failure")
                owner.logs.append(copy.deepcopy(event))

        class Nude:
            def detect(self, image, **kwargs):
                owner.observe_image("nude:" + kwargs["source"], image)
                if owner.fault == "nude":
                    raise ValueError("synthetic nude failure")
                return []

        class Person:
            def detect(self, image):
                owner.observe_image("person", image)
                if owner.fault == "person":
                    raise ValueError("synthetic person failure")
                return [PersonDetection("synthetic-person", "synthetic", 0.9,
                                        BoundingBox(0.1, 0.1, 0.7, 0.7))]

        class Clip:
            def classify(self, image, person_id, crop_id):
                owner.observe_image("clip", image)
                if owner.fault == "clip":
                    raise ValueError("synthetic clip failure")
                return PersonClassification(person_id, crop_id, "man", 0.9,
                    {"woman": 0.05, "man": 0.9, "uncertain": 0.03, "notPerson": 0.02},
                    512, 1.0, True)

        class Policy:
            def evaluate(self, response):
                owner.events.append(("policy", owner.action.value))
                if owner.fault == "policy":
                    raise RuntimeError("synthetic policy failure")
                if owner.nested is not None and not owner.nesting:
                    owner.nesting = True
                    try:
                        owner.nested()
                    finally:
                        owner.nesting = False
                return FilterDecision(owner.action, ("synthetic contract branch",))

        self.cache = Cache(True, 16, directory / "cache.sqlite3", 60,
            namespace="decode-reuse-contract", policy_fingerprint="synthetic",
            manifest_fingerprint="no-models")
        self.kwargs = dict(settings=settings, person_detector=Person(), mobileclip=Clip(),
            nudenet=Nude(), policy=Policy(), cache=self.cache, diagnostics=Diagnostics(),
            runtime_info={"transport": "synthetic-contract", "selectedProviders": {}})
        self.pipeline = module.ImageSafetyPipeline(**self.kwargs)

    def observe_image(self, stage, image):
        self.events.append((stage, image.size, image.mode,
                            hashlib.sha256(image.tobytes()).hexdigest()))
        self.refs.append(weakref.ref(image))

    def clock(self):
        self.clock_calls += 1
        return self.clock_calls / 1000

    def next_uuid(self):
        self.uuid_calls += 1
        return uuid.UUID(int=self.uuid_calls)

    def snapshot(self, outcome=None, error=None):
        return {
            "outcome": asdict(outcome) if outcome is not None else None,
            "error": error,
            "events": [item for item in self.events if item[0] != "decode"],
            "diagnostics": copy.deepcopy(self.logs),
            "clock_calls": self.clock_calls,
            "uuid_calls": self.uuid_calls,
        }

    def assert_released(self):
        gc.collect()
        assert all(ref() is None for ref in self.refs), "pipeline retained an image after return"


@contextmanager
def harness(module, directory, action, fault=None):
    directory.mkdir(parents=True, exist_ok=True)
    state = Harness(module, directory, action, fault)
    real_decode, real_rewrite = module.decode_image, module.rewrite_image
    decode_refs = []

    def decode(content, **kwargs):
        state.decode_calls += 1
        state.events.append(("decode", hashlib.sha256(content).hexdigest()))
        result = real_decode(content, **kwargs)
        ref = weakref.ref(result.image)
        decode_refs.append(ref)
        state.refs.append(ref)
        return result

    def rewrite(image, source_format, **kwargs):
        state.events.append(("rewrite", source_format, kwargs,
                             hashlib.sha256(image.tobytes()).hexdigest()))
        state.reuse_at_rewrite.append(bool(decode_refs and image is decode_refs[0]()))
        if state.fault == "rewrite":
            raise RuntimeError("synthetic rewrite failure")
        return real_rewrite(image, source_format, **kwargs)

    class SyntheticBytesIO(io.BytesIO):
        def __repr__(self):
            # Keep Pillow's complete corrupt-input error deterministic without
            # comparing unrelated allocation addresses or normalizing errors.
            return "<synthetic image input>"

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(image_decode, "io", types.SimpleNamespace(BytesIO=SyntheticBytesIO))
        patch.setattr(module, "decode_image", decode)
        patch.setattr(module, "rewrite_image", rewrite)
        patch.setattr(module, "perf_counter", state.clock)
        patch.setattr(module, "uuid", types.SimpleNamespace(uuid4=state.next_uuid))
        patch.setattr(module, "datetime",
            types.SimpleNamespace(now=lambda _tz: datetime(2026, 12, 12, tzinfo=UTC)))
        yield state, patch


def variants(baseline):
    return [("baseline", baseline), ("candidate", service)] if baseline else [("candidate", service)]


def pair_record(key, results):
    if "baseline" in results:
        assert results["candidate"]["snapshot"] == results["baseline"]["snapshot"]
    OBSERVATIONS[key] = json_ready(results)


def protected(action):
    return action in (FilterAction.BLUR, FilterAction.REPLACE)


@pytest.mark.parametrize("kind", FORMATS)
@pytest.mark.parametrize("action", ACTIONS)
def test_cache_miss_exact_parity_and_one_decode(baseline, tmp_path, kind, action):
    content, mime = encoded(kind)
    original = hashlib.sha256(content).hexdigest()
    results = {}
    for label, module in variants(baseline):
        with harness(module, tmp_path / label, action) as (state, _):
            outcome = state.pipeline.filter_bytes(content, mime, "synthetic://owned/image")
            expected = 2 if label == "baseline" and protected(action) else 1
            assert state.decode_calls == expected
            assert outcome.decision.action == action
            assert (outcome.replacement_bytes is not None) == protected(action)
            if protected(action):
                assert state.reuse_at_rewrite == [label == "candidate"]
            state.assert_released()
            results[label] = {"snapshot": state.snapshot(outcome), "decode_calls": state.decode_calls}
    assert hashlib.sha256(content).hexdigest() == original
    pair_record(f"miss/{kind}/{action.value}", results)


@pytest.mark.parametrize("action", ACTIONS)
def test_public_analyze_and_protected_cache_hit(baseline, tmp_path, action):
    content, mime = encoded()
    results = {}
    for label, module in variants(baseline):
        with harness(module, tmp_path / label, action) as (state, _):
            first = state.pipeline.analyze(content, mime)
            assert first.replacement_bytes is None and not first.cache_hit
            assert state.decode_calls == 1
            state.assert_released()
            second = state.pipeline.filter_bytes(content, mime)
            assert second.cache_hit
            assert state.decode_calls == (2 if protected(action) else 1)
            state.assert_released()
            results[label] = {"snapshot": [state.snapshot(first), asdict(second)],
                              "decode_calls": state.decode_calls}
    pair_record(f"cache-hit/{action.value}", results)


def error_result(call):
    try:
        call()
    except Exception as error:
        return (type(error).__module__, type(error).__name__,
                getattr(error, "reason", None), str(error))
    raise AssertionError("expected synthetic error")


@pytest.mark.parametrize("fault", ("empty", "corrupt", "animated", "policy", "cache",
                                  "diagnostics", "rewrite"))
def test_errors_order_and_release(baseline, tmp_path, fault):
    content, mime = encoded()
    if fault == "empty":
        content = b""
    elif fault == "corrupt":
        content = b"synthetic invalid image"
    elif fault == "animated":
        content, mime = animated()
    results = {}
    for label, module in variants(baseline):
        with harness(module, tmp_path / label, FilterAction.BLUR, fault) as (state, _):
            error = error_result(lambda: state.pipeline.filter_bytes(content, mime))
            state.assert_released()
            if fault == "rewrite":
                assert state.events[-1][0] == "rewrite"
                assert [event[0] for event in state.events].index("cache.put") < len(state.events) - 1
                assert state.decode_calls == (2 if label == "baseline" else 1)
            else:
                assert state.decode_calls == 1
            results[label] = {"snapshot": state.snapshot(error=error),
                              "decode_calls": state.decode_calls}
    pair_record(f"error/{fault}", results)


@pytest.mark.parametrize("content", (b"", b"synthetic invalid cached image"))
def test_protected_cache_hit_still_checks_decode_errors(baseline, tmp_path, content):
    results = {}
    for label, module in variants(baseline):
        with harness(module, tmp_path / label, FilterAction.REPLACE) as (state, _):
            state.cache.put(hashlib.sha256(content).hexdigest(), {"cached": True},
                            FilterDecision(FilterAction.REPLACE, ("cached",)))
            error = error_result(lambda: state.pipeline.filter_bytes(content, "image/png"))
            state.assert_released()
            assert state.decode_calls == 1
            assert [event[0] for event in state.events] == [
                "cache.put", "cache.get", "diagnostic", "decode"]
            results[label] = {"snapshot": state.snapshot(error=error),
                              "decode_calls": state.decode_calls}
    pair_record(f"cached-error/{len(content)}", results)


@pytest.mark.parametrize("fault", ("nude", "person", "clip"))
@pytest.mark.parametrize("action", (FilterAction.BLUR, FilterAction.REPLACE))
def test_inference_failure_reports_remain_exact(baseline, tmp_path, fault, action):
    content, mime = encoded()
    results = {}
    for label, module in variants(baseline):
        with harness(module, tmp_path / label, action, fault) as (state, _):
            outcome = state.pipeline.filter_bytes(content, mime)
            assert any(report["error"] is not None
                       for report in outcome.response["pipeline"]["modules"].values())
            state.assert_released()
            assert state.decode_calls == (2 if label == "baseline" else 1)
            results[label] = {"snapshot": state.snapshot(outcome),
                              "decode_calls": state.decode_calls}
    pair_record(f"inference-error/{fault}/{action.value}", results)


@pytest.mark.parametrize("custom", ("subclass", "instance", "class"))
@pytest.mark.parametrize("action", ACTIONS)
def test_custom_analyze_dispatch_is_preserved(baseline, tmp_path, custom, action):
    content, mime = encoded()
    results = {}
    for label, module in variants(baseline):
        with harness(module, tmp_path / label, action) as (state, patch):
            original_analyze = module.ImageSafetyPipeline.analyze

            def override(self, content, mime_type, url=None):
                state.events.append(("customAnalyze", custom))
                return original_analyze(self, content, mime_type, url)

            if custom == "subclass":
                subclass = type("SyntheticPipeline", (module.ImageSafetyPipeline,),
                                {"analyze": override})
                state.pipeline = subclass(**state.kwargs)
            elif custom == "instance":
                patch.setattr(state.pipeline, "analyze", types.MethodType(override, state.pipeline))
            else:
                patch.setattr(module.ImageSafetyPipeline, "analyze", override)
            outcome = state.pipeline.filter_bytes(content, mime)
            assert state.decode_calls == (2 if protected(action) else 1)
            assert state.events[0] == ("customAnalyze", custom)
            state.assert_released()
            results[label] = {"snapshot": state.snapshot(outcome),
                              "decode_calls": state.decode_calls}
    pair_record(f"custom/{custom}/{action.value}", results)


@pytest.mark.parametrize("action", (FilterAction.BLUR, FilterAction.REPLACE))
def test_successive_requests_retain_no_image(baseline, tmp_path, action):
    first, mime = encoded(variant=1)
    second, _ = encoded(variant=2)
    results = {}
    for label, module in variants(baseline):
        with harness(module, tmp_path / label, action) as (state, _):
            outcomes = []
            for content in (first, second, first):
                outcomes.append(state.pipeline.filter_bytes(content, mime))
                state.assert_released()
            assert outcomes[0].replacement_bytes != outcomes[1].replacement_bytes or action == FilterAction.REPLACE
            assert outcomes[0].replacement_bytes == outcomes[2].replacement_bytes
            assert outcomes[2].cache_hit
            assert state.decode_calls == (5 if label == "baseline" else 3)
            results[label] = {"snapshot": [asdict(item) for item in outcomes],
                              "decode_calls": state.decode_calls}
    pair_record(f"successive/{action.value}", results)


def test_reentrant_request_has_its_own_raster(baseline, tmp_path):
    outer, mime = encoded(variant=3)
    inner, _ = encoded(variant=4)
    results = {}
    for label, module in variants(baseline):
        with harness(module, tmp_path / label, FilterAction.BLUR) as (state, _):
            nested = []
            state.nested = lambda: nested.append(state.pipeline.filter_bytes(inner, mime))
            outcome = state.pipeline.filter_bytes(outer, mime)
            state.nested = None
            assert len(nested) == 1
            assert outcome.content_hash != nested[0].content_hash
            assert outcome.replacement_bytes != nested[0].replacement_bytes
            assert state.decode_calls == (4 if label == "baseline" else 2)
            state.assert_released()
            results[label] = {"snapshot": [state.snapshot(outcome), asdict(nested[0])],
                              "decode_calls": state.decode_calls}
    pair_record("reentrant", results)


@pytest.mark.parametrize("action", ACTIONS)
def test_foreign_bound_analyze_keeps_its_receiver(baseline, tmp_path, action):
    content, mime = encoded()
    results = {}
    for label, module in variants(baseline):
        with harness(module, tmp_path / label / "caller", FilterAction.ALLOW) as (state, _):
            foreign = Harness(module, tmp_path / label / "foreign", action)
            state.pipeline.analyze = foreign.pipeline.analyze
            outcome = state.pipeline.filter_bytes(content, mime)
            assert outcome.decision.action == action
            assert state.cache.stats()["memoryEntries"] == 0
            assert foreign.cache.stats()["memoryEntries"] == 1
            assert any(event[0] == "person" for event in foreign.events)
            assert not any(event[0] == "person" for event in state.events)
            assert state.decode_calls == (2 if protected(action) else 1)
            state.assert_released()
            foreign.assert_released()
            results[label] = {
                "snapshot": [state.snapshot(outcome), foreign.snapshot()],
                "decode_calls": state.decode_calls,
            }
    pair_record(f"foreign-receiver/{action.value}", results)


@pytest.mark.parametrize("adapter", ("nudenet", "yolox", "mobileclip"))
def test_real_tensor_preparation_does_not_mutate_input(adapter):
    import numpy as np
    from local_image_filter.inference.mobileclip import MobileCLIPClassifier
    from local_image_filter.inference.nudenet_decoder import NudeNetYoloV8Decoder
    from local_image_filter.inference.yolox_decoder import YoloXDecoder

    content, _ = encoded()
    with Image.open(io.BytesIO(content)) as opened:
        image = opened.convert("RGB")
    original = (image.size, image.mode, image.tobytes())
    cls = {"nudenet": NudeNetYoloV8Decoder, "yolox": YoloXDecoder,
           "mobileclip": MobileCLIPClassifier}[adapter]
    instance = cls.__new__(cls)
    instance.input_size = 32
    if adapter == "mobileclip":
        instance.image_scale = 1.0 / 255.0
        instance.mean = np.asarray([0.0, 0.0, 0.0], dtype=np.float32)
        instance.std = np.asarray([1.0, 1.0, 1.0], dtype=np.float32)
    prepared = instance._tensor(image)
    tensor = prepared[0] if isinstance(prepared, tuple) else prepared
    assert tensor.dtype == np.float32
    assert (image.size, image.mode, image.tobytes()) == original
    OBSERVATIONS[f"input-immutability/{adapter}"] = {
        "input_sha256": hashlib.sha256(original[2]).hexdigest(),
        "tensor_shape": list(tensor.shape), "native_session_constructed": False,
    }


def test_public_signatures_stay_unchanged(baseline):
    if baseline:
        for name in ("analyze", "filter_bytes"):
            assert inspect.signature(getattr(service.ImageSafetyPipeline, name)) == inspect.signature(
                getattr(baseline.ImageSafetyPipeline, name))
    OBSERVATIONS["public-signatures"] = {
        name: str(inspect.signature(getattr(service.ImageSafetyPipeline, name)))
        for name in ("analyze", "filter_bytes")
    }
