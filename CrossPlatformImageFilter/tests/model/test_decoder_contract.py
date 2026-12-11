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
