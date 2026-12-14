from __future__ import annotations

import numpy as np
import pytest

from test_mobileclip_tensor_identity import PROFILE_CASES, _image, _invoke, _pair


@pytest.mark.parametrize("mode", ["RGB", "RGBA", "L", "P", "CMYK"])
@pytest.mark.parametrize("size", [16, 256])
@pytest.mark.parametrize("dimensions", [(17, 31), (31, 17)])
def test_identity_tensor_is_ready_for_native_nchw_without_copy(mode, size, dimensions):
    baseline, candidate = _pair(input_size=size)
    image = _image(mode).resize(dimensions)
    before = image.tobytes()
    expected = baseline._tensor(image)
    actual = candidate._tensor(image)

    assert actual.shape == expected.shape == (1, 3, size, size)
    assert actual.dtype == expected.dtype == np.float32
    assert actual.tobytes() == expected.tobytes()
    assert actual.flags.c_contiguous
    assert actual.flags.writeable
    assert np.ascontiguousarray(actual) is actual
    assert image.tobytes() == before


# Case18 is the valid float32 identity profile with signed zero means.
# Every other existing nonidentity/dynamic case retains its exact old layout.
@pytest.mark.parametrize("profile_index", [i for i in range(len(PROFILE_CASES)) if i != 18])
def test_unusual_profiles_preserve_the_original_layout(profile_index):
    mean, std = PROFILE_CASES[profile_index]
    baseline, candidate = _pair(mean=mean, std=std)
    expected, old_warnings = _invoke(baseline, _image())
    actual, new_warnings = _invoke(candidate, _image())

    assert new_warnings == old_warnings
    assert actual[0] == expected[0]
    if actual[0] == "error":
        assert actual[1:] == expected[1:]
    else:
        assert actual[1].strides == expected[1].strides
        assert actual[1].flags.c_contiguous == expected[1].flags.c_contiguous
        assert actual[1].flags.f_contiguous == expected[1].flags.f_contiguous


@pytest.mark.parametrize("scale", [1.0, 1.0 / 255.0, 1e-300])
def test_identity_scale_boundaries_keep_bytes_and_native_layout(scale):
    baseline, candidate = _pair(image_scale=scale)
    expected, old_warnings = _invoke(baseline, _image())
    actual, new_warnings = _invoke(candidate, _image())

    assert new_warnings == old_warnings
    assert actual[0] == expected[0] == "value"
    assert actual[1].tobytes() == expected[1].tobytes()
    assert actual[1].flags.c_contiguous


def test_classification_hands_native_session_a_contiguous_exact_tensor():
    baseline, candidate = _pair(input_size=256)
    image = _image()
    expected = baseline._tensor(image)
    returned = np.arange(512, dtype=np.float32)[None, :] / 512

    class Session:
        def __init__(self, require_contiguous):
            self.require_contiguous = require_contiguous
            self.calls = 0

        def run(self, feeds, outputs):
            self.calls += 1
            assert set(feeds) == {"image"}
            assert outputs == ["embedding"]
            assert feeds["image"].tobytes() == expected.tobytes()
            if self.require_contiguous:
                assert feeds["image"].flags.c_contiguous
            return [returned.copy()]

    for classifier, require_contiguous in [(baseline, False), (candidate, True)]:
        classifier.input_name, classifier.output_name = "image", "embedding"
        classifier.class_names = ["woman", "man", "uncertain", "notPerson"]
        classifier.embeddings = np.eye(4, 512, dtype=np.float32)
        classifier.temperature = 100.0
        classifier.session = Session(require_contiguous)

    # The baseline environment binds the actual parent source during validation.
    # The ordinary suite's small arithmetic oracle only supplies _tensor.
    if not hasattr(baseline, "classify"):
        from local_image_filter.inference.mobileclip import MobileCLIPClassifier
        baseline.classify = MobileCLIPClassifier.classify.__get__(baseline)
    assert candidate.classify(image, "person-1", "crop-1") == baseline.classify(image, "person-1", "crop-1")
    assert candidate.session.calls == baseline.session.calls == 1
