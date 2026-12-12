from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from local_image_filter.inference.base import InferenceError
from local_image_filter.inference.nudenet_decoder import NudeNetYoloV8Decoder
from local_image_filter.inference.yolox_decoder import YoloXDecoder


class FrozenSession:
    def __init__(self, output: np.ndarray) -> None:
        self.output = output
        self.inputs = [SimpleNamespace(name="images", type="tensor(float)")]
        self.outputs = [SimpleNamespace(name="output")]

    def run(self, feeds):
        return [self.output]


def decoder(kind, rows, *, class_count=3, threshold=0.5, unbatched=False):
    output = rows.T[None] if kind == "nudenet" else rows if unbatched else rows[None]
    cls = NudeNetYoloV8Decoder if kind == "nudenet" else YoloXDecoder
    return cls(
        FrozenSession(output),
        input_size=32,
        class_count=class_count,
        confidence_threshold=threshold,
        iou_threshold=0.5,
    )


def rows_for(kind, scores, *, coordinates=None, objectness=None, dtype=np.float32):
    scores = np.asarray(scores, dtype=dtype)
    coordinates = coordinates or [[8 + 8 * index, 8, 4, 4] for index in range(len(scores))]
    prefix = np.asarray(coordinates, dtype=dtype)
    if kind == "yolox":
        obj = np.ones((len(scores), 1), dtype=dtype)
        if objectness is not None:
            obj[:, 0] = objectness
        prefix = np.concatenate((prefix, obj), axis=1)
    return np.concatenate((prefix, scores), axis=1)


IMAGE = Image.new("RGB", (32, 32), "white")


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
@pytest.mark.parametrize("dtype", [np.float16, np.float32, np.float64])
def test_first_class_tie_and_stable_class_aware_nms(kind, dtype):
    rows = rows_for(
        kind,
        [[0, 0.75, 0.75], [0, 0.75, 0.75], [0, 0.75, 0.75], [0.75, 0, 0]],
        coordinates=[[8, 8, 8, 8], [9, 8, 8, 8], [24, 24, 8, 8], [8, 8, 8, 8]],
        dtype=dtype,
    )
    result = decoder(kind, rows).detect(IMAGE)
    assert [(box.class_index, box.x, box.y, box.confidence) for box in result] == [
        (1, 0.125, 0.125, 0.75),
        (1, 0.625, 0.625, 0.75),
        (0, 0.125, 0.125, 0.75),
    ]


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
def test_threshold_is_inclusive_and_preserves_adjacent_float32_values(kind):
    middle = np.float32(0.5)
    below = np.nextafter(middle, np.float32(0))
    above = np.nextafter(middle, np.float32(1))
    rows = rows_for(kind, [[below, 0, 0], [middle, 0, 0], [above, 0, 0]])
    result = decoder(kind, rows).detect(IMAGE)
    assert [box.confidence for box in result] == [float(above), float(middle)]
    assert [box.x for box in result] == [22 / 32, 14 / 32]


def test_yolox_keeps_python_float_confidence_multiplication():
    objectness, score = np.float32(0.1), np.float32(0.7)
    exact = float(objectness) * float(score)
    rounded = float(objectness * score)
    assert exact != rounded
    rows = rows_for("yolox", [[score, 0, 0]], objectness=[objectness])
    result = decoder("yolox", rows, threshold=exact).detect(IMAGE)
    assert len(result) == 1
    assert result[0].confidence == exact
    assert decoder("yolox", rows, threshold=np.nextafter(exact, np.inf)).detect(IMAGE) == []


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
@pytest.mark.parametrize("reverse", [False, True])
def test_invalid_confidence_error_uses_first_offending_row(kind, reverse):
    rows = rows_for(kind, [[1.25, 0, 0], [-0.5, -0.6, -0.7]])
    if reverse:
        rows = rows[::-1]
    expected = "-0.5" if reverse else "1.25"
    with pytest.raises(InferenceError, match=f"invalid confidence {expected}"):
        decoder(kind, rows).detect(IMAGE)


def test_yolox_preserves_product_validation_instead_of_validating_factors():
    rows = rows_for("yolox", [[-0.8, -0.9, -1]], objectness=[-0.5])
    result = decoder("yolox", rows, threshold=0.3).detect(IMAGE)
    assert len(result) == 1
    assert result[0].confidence == float(rows[0, 4]) * float(rows[0, 5])


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
@pytest.mark.parametrize("nonfinite", [np.nan, np.inf, -np.inf])
def test_global_nonfinite_error_precedes_earlier_invalid_confidence(kind, nonfinite):
    rows = rows_for(kind, [[1.25, 0, 0], [0.75, 0, 0]])
    rows[1, 0] = nonfinite
    with pytest.raises(InferenceError, match="output contains NaN or Infinity"):
        decoder(kind, rows).detect(IMAGE)


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
def test_shape_error_precedes_nonfinite_check(kind):
    rows = rows_for(kind, [[np.nan, 0]])
    with pytest.raises(InferenceError, match="expected"):
        decoder(kind, rows, class_count=3).detect(IMAGE)


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
@pytest.mark.parametrize("classes", [0, -1, 3])
def test_empty_box_axis_remains_empty_for_every_accepted_shape(kind, classes):
    offset = 4 if kind == "nudenet" else 5
    rows = np.zeros((0, offset + classes), dtype=np.float32)
    assert decoder(kind, rows, class_count=classes).detect(IMAGE) == []


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
def test_nonempty_output_with_no_class_scores_keeps_argmax_error(kind):
    offset = 4 if kind == "nudenet" else 5
    rows = np.zeros((1, offset), dtype=np.float32)
    with pytest.raises(ValueError, match="attempt to get argmax of an empty sequence"):
        decoder(kind, rows, class_count=0).detect(IMAGE)


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
def test_negative_declared_class_count_preserves_original_error_order(kind):
    offset = 4 if kind == "nudenet" else 5
    rows = np.zeros((1, offset - 1), dtype=np.float32)
    error_type = ValueError if kind == "nudenet" else IndexError
    with pytest.raises(error_type):
        decoder(kind, rows, class_count=-1).detect(IMAGE)


def test_yolox_accepts_unbatched_output_without_changing_results():
    rows = rows_for("yolox", [[0.75, 0, 0], [0, 0.6, 0]])
    assert decoder("yolox", rows, unbatched=True).detect(IMAGE) == decoder(
        "yolox", rows
    ).detect(IMAGE)


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
def test_noncontiguous_class_storage_and_negative_row_stride(kind):
    rows = rows_for(kind, [[0.75, 0, 0], [0, 0.6, 0], [0, 0, 0.9]])
    padded = np.zeros((rows.shape[0], rows.shape[1] * 2), dtype=rows.dtype)
    padded[:, ::2] = rows
    view = padded[::-1, ::2]
    assert not view.flags.c_contiguous
    assert decoder(kind, view).detect(IMAGE) == decoder(kind, rows).detect(IMAGE)


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
def test_clipping_and_subpixel_rejection_are_unchanged(kind):
    rows = rows_for(
        kind,
        [[0.75, 0, 0], [0.9, 0, 0], [0, 0.8, 0]],
        coordinates=[[0, 0, 8, 8], [12, 12, 0.5, 8], [40, 40, 8, 8]],
    )
    result = decoder(kind, rows).detect(IMAGE)
    assert len(result) == 1
    assert (result[0].x, result[0].y, result[0].width, result[0].height) == (0, 0, 0.125, 0.125)


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
def test_plain_float_threshold_between_adjacent_float32_values(kind):
    below = np.float32(0.5)
    above = np.nextafter(below, np.float32(1))
    threshold = (float(below) + float(above)) / 2
    rows = rows_for(kind, [[below, 0, 0], [above, 0, 0]])
    result = decoder(kind, rows, threshold=threshold).detect(IMAGE)
    assert [box.confidence for box in result] == [float(above)]


def test_yolox_plain_float_threshold_uses_unrounded_product():
    objectness, score = np.float32(0.1), np.float32(0.7)
    exact = float(objectness) * float(score)
    rows = rows_for("yolox", [[score, 0, 0]], objectness=[objectness])
    assert decoder("yolox", rows, threshold=exact).detect(IMAGE)[0].confidence == exact
    above = float(np.nextafter(exact, np.inf))
    assert type(above) is float
    assert decoder("yolox", rows, threshold=above).detect(IMAGE) == []


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
@pytest.mark.parametrize("threshold,accepted", [(float("nan"), True), (float("inf"), False), (-float("inf"), True)])
def test_nonfinite_threshold_keeps_scalar_comparison_and_confidence_errors(kind, threshold, accepted):
    rows = rows_for(kind, [[0.25, 0, 0]])
    assert bool(decoder(kind, rows, threshold=threshold).detect(IMAGE)) is accepted
    invalid = rows_for(kind, [[0.25, 0, 0], [1.25, 0, 0]])
    with pytest.raises(InferenceError, match="invalid confidence 1.25"):
        decoder(kind, invalid, threshold=threshold).detect(IMAGE)


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
def test_unusual_threshold_observes_every_scalar_comparison_in_order(kind):
    class ObservedThreshold:
        def __init__(self):
            self.seen = []

        def __gt__(self, confidence):
            self.seen.append(confidence)
            return confidence < 0.5

    threshold = ObservedThreshold()
    rows = rows_for(kind, [[0.25, 0, 0], [0.5, 0, 0], [0.75, 0, 0]])
    result = decoder(kind, rows, threshold=threshold).detect(IMAGE)
    assert threshold.seen == [0.25, 0.5, 0.75]
    assert [box.confidence for box in result] == [0.75, 0.5]


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
@pytest.mark.parametrize("invalid", [-0.5, 1.25])
def test_skippable_rows_do_not_hide_later_invalid_confidence(kind, invalid):
    rows = rows_for(kind, [[0.25, 0, 0], [invalid, invalid - 0.1, invalid - 0.2]])
    with pytest.raises(InferenceError, match=f"invalid confidence {invalid}"):
        decoder(kind, rows).detect(IMAGE)


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
def test_geometry_error_precedes_later_invalid_confidence(kind):
    class GeometryImage:
        @property
        def width(self):
            raise ArithmeticError("geometry-before-later-confidence")

    rows = rows_for(kind, [[0.75, 0, 0], [1.25, 0, 0]])
    adapter = decoder(kind, rows)
    adapter._tensor = lambda image: (np.zeros((1, 3, 1, 1), dtype=np.float32), 1)
    with pytest.raises(ArithmeticError, match="geometry-before-later-confidence"):
        adapter.detect(GeometryImage())


@pytest.mark.parametrize("kind", ["nudenet", "yolox"])
def test_global_nonfinite_validation_survives_strict_numpy_error_mode(kind):
    rows = rows_for(kind, [[0.1, 0, 0], [0.1, 0, 0]])
    rows[1, 0] = np.inf
    with np.errstate(all="raise"):
        with pytest.raises(InferenceError, match="output contains NaN or Infinity"):
            decoder(kind, rows).detect(IMAGE)


def test_yolox_float32_extremes_do_not_create_numpy_product_errors():
    tiny = np.nextafter(np.float32(0), np.float32(1))
    huge = np.float32(np.finfo(np.float32).max)
    rows = rows_for("yolox", [[tiny, tiny, tiny]], objectness=[tiny])
    with np.errstate(all="raise"):
        result = decoder("yolox", rows, threshold=0.0).detect(IMAGE)
        assert result[0].confidence == float(tiny) * float(tiny)
        invalid = rows_for("yolox", [[huge, huge, huge]], objectness=[huge])
        with pytest.raises(InferenceError, match="invalid confidence"):
            decoder("yolox", invalid).detect(IMAGE)
