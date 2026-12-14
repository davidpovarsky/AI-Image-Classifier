from __future__ import annotations

import importlib.util
import os
import warnings
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageOps

from local_image_filter.inference.mobileclip import MobileCLIPClassifier

class _OriginalTensor:
    """Pre-change arithmetic oracle for ordinary repository test runs."""

    def _tensor(self, image: Image.Image) -> np.ndarray:
        fitted = ImageOps.fit(
            image.convert("RGB"),
            (self.input_size, self.input_size),
            method=Image.Resampling.BICUBIC,
            centering=(0.5, 0.5),
        )
        values = np.asarray(fitted, dtype=np.float32) * self.image_scale
        values = (values - self.mean) / np.maximum(self.std, 1e-12)
        return np.transpose(values, (2, 0, 1))[None, ...]


class _Reference:
    MobileCLIPClassifier = _OriginalTensor


# A frozen validation run additionally binds the exact parent-commit module.
_baseline = _Reference
if baseline_path := os.environ.get("PURELINE_BASELINE_MOBILECLIP"):
    _spec = importlib.util.spec_from_file_location(
        "local_image_filter.inference._tensor_identity_baseline", Path(baseline_path)
    )
    assert _spec is not None and _spec.loader is not None
    _baseline = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_baseline)

OBSERVATIONS = []


class ProfileArray(np.ndarray):
    pass


def _instance(cls, **changes):
    result = cls.__new__(cls)
    result.input_size = 16
    result.image_scale = 1.0 / 255.0
    result.mean = np.asarray([0.0, 0.0, 0.0], dtype=np.float32)
    result.std = np.asarray([1.0, 1.0, 1.0], dtype=np.float32)
    for key, value in changes.items():
        setattr(result, key, value.copy() if isinstance(value, np.ndarray) else value)
    return result


def _image(mode="RGB"):
    values = np.arange(31 * 17 * 3, dtype=np.uint16).reshape(17, 31, 3)
    return Image.fromarray((values % 256).astype(np.uint8)).convert(mode)


def _invoke(classifier, image):
    with warnings.catch_warnings(record=True) as captured, np.errstate(all="warn"):
        warnings.simplefilter("always")
        try:
            value = classifier._tensor(image)
            result = ("value", value)
        except Exception as error:
            result = ("error", type(error), str(error))
    return result, [(item.category, str(item.message)) for item in captured]


def _compare(baseline, candidate, image):
    old, old_warnings = _invoke(baseline, image)
    new, new_warnings = _invoke(candidate, image)
    assert old_warnings == new_warnings
    assert old[0] == new[0]
    if old[0] == "error":
        assert old[1:] == new[1:]
        OBSERVATIONS.append({"kind": "error", "type": old[1].__name__, "message": old[2]})
        return
    expected, actual = old[1], new[1]
    assert type(actual) is type(expected)
    assert actual.dtype == expected.dtype
    assert actual.shape == expected.shape
    assert actual.strides == expected.strides
    assert actual.flags.writeable == expected.flags.writeable
    assert actual.flags.c_contiguous == expected.flags.c_contiguous
    assert actual.flags.f_contiguous == expected.flags.f_contiguous
    assert actual.tobytes() == expected.tobytes()
    OBSERVATIONS.append({
        "kind": "tensor", "dtype": str(actual.dtype), "shape": list(actual.shape),
        "strides": list(actual.strides), "bytes": actual.nbytes,
    })


def _pair(**changes):
    return (
        _instance(_baseline.MobileCLIPClassifier, **changes),
        _instance(MobileCLIPClassifier, **changes),
    )


@pytest.mark.parametrize("mode", ["RGB", "RGBA", "L", "P", "CMYK"])
@pytest.mark.parametrize("size", [1, 16, 256])
def test_identity_tensor_matches_original(mode, size):
    image = _image(mode)
    original_pixels = image.tobytes()
    baseline, candidate = _pair(input_size=size)
    _compare(baseline, candidate, image)
    assert image.tobytes() == original_pixels


@pytest.mark.parametrize("scale", [
    1.0, 1.0 / 255.0, 0.0, -0.0, -1.0, float("nan"), float("inf"),
    1e40, 1e-300, np.float32(1.0 / 255.0), True,
])
def test_scale_boundaries_preserve_tensor_warnings_and_errors(scale):
    baseline, candidate = _pair(image_scale=scale)
    _compare(baseline, candidate, _image())


PROFILE_CASES = [
    (np.array([0x7f800001, 0, 0], dtype=np.uint32).view(np.float32),
     np.ones(3, dtype=np.float32)),
    (np.zeros(3, dtype=np.float32),
     np.array([0x7f800001, 0x3f800000, 0x3f800000], dtype=np.uint32).view(np.float32)),
    (np.array([0.2, 0.4, 0.6], dtype=np.float32), np.ones(3, dtype=np.float32)),
    (np.zeros(3, dtype=np.float32), np.array([0.2, 0.5, 2.0], dtype=np.float32)),
    (np.zeros(3, dtype=np.float32), np.zeros(3, dtype=np.float32)),
    (np.zeros(3, dtype=np.float32), -np.ones(3, dtype=np.float32)),
    (np.array([np.nan, 0, 0], dtype=np.float32), np.ones(3, dtype=np.float32)),
    (np.zeros(3, dtype=np.float32), np.array([np.nan, 1, 1], dtype=np.float32)),
    (np.array([np.inf, 0, 0], dtype=np.float32), np.ones(3, dtype=np.float32)),
    (np.zeros(3, dtype=np.float32), np.array([np.inf, 1, 1], dtype=np.float32)),
    (np.zeros(3, dtype=np.float64), np.ones(3, dtype=np.float64)),
    (np.zeros(3, dtype=np.float16), np.ones(3, dtype=np.float16)),
    (np.zeros(3, dtype=np.int32), np.ones(3, dtype=np.int32)),
    ([0, 0, 0], [1, 1, 1]),
    (0.0, 1.0),
    (np.zeros(1, dtype=np.float32), np.ones(1, dtype=np.float32)),
    (np.zeros((1, 1, 3), dtype=np.float32), np.ones((1, 1, 3), dtype=np.float32)),
    (np.zeros(2, dtype=np.float32), np.ones(2, dtype=np.float32)),
    (np.array([-0.0, 0.0, -0.0], dtype=np.float32), np.ones(3, dtype=np.float32)),
    (np.zeros(3, dtype=np.float32).view(ProfileArray),
     np.ones(3, dtype=np.float32).view(ProfileArray)),
]


@pytest.mark.parametrize("mean,std", PROFILE_CASES)
def test_nonidentity_and_dynamic_profile_types_keep_original_behavior(mean, std):
    baseline, candidate = _pair(mean=mean, std=std)
    _compare(baseline, candidate, _image())


def test_profile_mutations_are_observed_on_every_call():
    baseline, candidate = _pair()
    image = _image()
    for field, value in [
        ("mean", np.array([0.0, 0.0, 0.0], dtype=np.float32)),
        ("mean", np.array([0.3, 0.2, 0.1], dtype=np.float32)),
        ("std", np.array([0.5, 0.0, 2.0], dtype=np.float32)),
        ("mean", np.zeros(3, dtype=np.float64)),
        ("std", np.ones(3, dtype=np.float64)),
        ("mean", np.zeros(3, dtype=np.float32)),
        ("std", np.ones(3, dtype=np.float32)),
    ]:
        for classifier in (baseline, candidate):
            setattr(classifier, field, value.copy())
        _compare(baseline, candidate, image)
    for classifier in (baseline, candidate):
        classifier.mean[1] = 0.25
    _compare(baseline, candidate, image)
    for classifier in (baseline, candidate):
        classifier.mean[1] = 0.0
        classifier.std.flags.writeable = False
        classifier.mean.flags.writeable = False
    _compare(baseline, candidate, Image.new("RGB", (17, 31), "black"))


def test_result_ownership_and_independent_requests_are_preserved():
    baseline, candidate = _pair()
    image = _image()
    original_pixels = image.tobytes()
    old = baseline._tensor(image)
    first = candidate._tensor(image)
    second = candidate._tensor(image)
    assert not np.shares_memory(first, second)
    assert not np.shares_memory(first, candidate.mean)
    assert not np.shares_memory(first, candidate.std)
    first[...] = 0.75
    assert second.tobytes() == old.tobytes()
    assert image.tobytes() == original_pixels
    assert candidate.mean.tobytes() == np.zeros(3, dtype=np.float32).tobytes()
    assert candidate.std.tobytes() == np.ones(3, dtype=np.float32).tobytes()
    _compare(baseline, candidate, image)


@pytest.mark.parametrize("size,image", [(16, None), (0, _image()), (-1, _image())])
def test_invalid_tensor_inputs_keep_original_errors(size, image):
    baseline, candidate = _pair(input_size=size)
    _compare(baseline, candidate, image)
