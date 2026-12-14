"""Bitwise and ownership contracts for NudeNet's float32 input buffer.

The arithmetic oracle is the preserved pre-optimization tensor operation. These
tests use image bytes and fake session output only; no model runtime is imported.
"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from local_image_filter.inference.nudenet_decoder import NudeNetYoloV8Decoder


def _original_tensor(image: Image.Image, input_size: int):
    rgb = image.convert("RGB")
    square_size = max(rgb.width, rgb.height)
    square = Image.new("RGB", (square_size, square_size), (0, 0, 0))
    square.paste(rgb, (0, 0))
    resized = square.resize((input_size, input_size), Image.Resampling.BILINEAR)
    values = np.asarray(resized, dtype=np.float32) / 255.0
    return np.ascontiguousarray(values.transpose(2, 0, 1))[None], square_size


def _decoder(input_size=320):
    instance = NudeNetYoloV8Decoder.__new__(NudeNetYoloV8Decoder)
    instance.input_size = input_size
    return instance


def _image(mode, dimensions):
    width, height = dimensions
    if not width or not height:
        return Image.new(mode, dimensions)
    data = (np.arange(width * height * 3, dtype=np.uint32).reshape(height, width, 3) * 37 + 19) % 256
    rgb = Image.fromarray(data.astype(np.uint8))
    if mode == "P":
        return rgb.quantize(colors=17)
    return rgb.convert(mode)


@pytest.mark.parametrize("mode", ["RGB", "RGBA", "L", "LA", "P", "CMYK", "I", "F"])
@pytest.mark.parametrize("dimensions", [(1, 1), (23, 61), (61, 23), (257, 99)])
@pytest.mark.parametrize("input_size", [1, 31, 320])
def test_tensor_bits_geometry_and_input_lifetime_match_original(mode, dimensions, input_size):
    image = _image(mode, dimensions)
    before = (image.mode, image.size, image.tobytes())
    expected, expected_square = _original_tensor(image, input_size)
    actual, square_size = _decoder(input_size)._tensor(image)

    assert actual.dtype == np.float32
    assert actual.shape == (1, 3, input_size, input_size)
    assert actual.flags.c_contiguous
    assert np.isfinite(actual).all()
    assert actual.tobytes() == expected.tobytes()
    assert square_size == expected_square
    assert (image.mode, image.size, image.tobytes()) == before


def test_all_uint8_values_keep_division_bits_and_rgb_channel_order():
    values = np.arange(256, dtype=np.uint8)
    rgb = np.stack(
        [np.tile(values, (256, 1)), np.tile(values[:, None], (1, 256)),
         np.tile(values[::-1], (256, 1))],
        axis=2,
    )
    tensor, square_size = _decoder(256)._tensor(Image.fromarray(rgb))
    # Independent scalar float32 divisions cover every source intensity. Using a
    # reciprocal multiplication here would change some of these exact bits.
    lookup = np.array([np.float32(int(v)) / np.float32(255) for v in values], dtype=np.float32)
    expected = np.stack([lookup[rgb[:, :, channel]] for channel in range(3)])[None]
    assert tensor.tobytes() == expected.tobytes()
    assert square_size == 256


def test_black_padding_remains_top_left_aligned_without_resampling_shift():
    image = Image.new("RGB", (3, 1))
    image.putdata([(255, 0, 0), (0, 255, 0), (0, 0, 255)])
    tensor, square_size = _decoder(3)._tensor(image)
    assert square_size == 3
    assert np.array_equal(tensor[0, :, 0, :], np.eye(3, dtype=np.float32))
    assert not tensor[0, :, 1:, :].any()


@pytest.mark.parametrize("dimensions", [(0, 7), (7, 0), (0, 0)])
def test_zero_area_image_result_or_error_matches_original(dimensions):
    image = Image.new("RGB", dimensions)
    try:
        expected, expected_square = _original_tensor(image, 31)
    except Exception as expected_error:
        with pytest.raises(type(expected_error)) as actual_error:
            _decoder(31)._tensor(image)
        assert str(actual_error.value) == str(expected_error)
    else:
        actual, square_size = _decoder(31)._tensor(image)
        assert actual.tobytes() == expected.tobytes()
        assert square_size == expected_square


@pytest.mark.parametrize("input_size", [0, -1, None, "320"])
def test_invalid_size_keeps_original_error(input_size):
    image = _image("RGB", (7, 3))
    with pytest.raises(Exception) as expected_error:
        _original_tensor(image, input_size)
    with pytest.raises(type(expected_error.value)) as actual_error:
        _decoder(input_size)._tensor(image)
    assert str(actual_error.value) == str(expected_error.value)


def test_returned_buffers_do_not_share_state_between_calls_or_with_image():
    image = _image("RGB", (17, 29))
    before = image.tobytes()
    detector = _decoder(31)
    first, _ = detector._tensor(image)
    second, _ = detector._tensor(image)
    expected = second.tobytes()
    assert not np.shares_memory(first, second)
    first.fill(7.0)
    assert second.tobytes() == expected
    assert image.tobytes() == before


def test_detect_submits_exact_contiguous_float32_tensor_to_session():
    image = _image("RGBA", (29, 17))
    expected, _ = _original_tensor(image, 31)

    class Session:
        inputs = [SimpleNamespace(name="images", type="tensor(float)")]
        outputs = [SimpleNamespace(name="detections")]

        def __init__(self):
            self.calls = 0

        def run(self, feeds):
            self.calls += 1
            assert set(feeds) == {"images"}
            tensor = feeds["images"]
            assert tensor.dtype == np.float32 and tensor.flags.c_contiguous
            assert tensor.tobytes() == expected.tobytes()
            return [np.empty((1, 22, 0), dtype=np.float32)]

    session = Session()
    detector = NudeNetYoloV8Decoder(
        session, input_size=31, class_count=18,
        confidence_threshold=0.20, iou_threshold=0.45,
    )
    assert detector.detect(image) == []
    assert session.calls == 1
