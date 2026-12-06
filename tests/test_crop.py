"""Tests for cropping to the document's aspect ratio."""

import pytest

from core.crop import crop_box, excess_pixels, split_excess


def test_matching_photo_needs_no_crop():
    assert excess_pixels(350, 450, 35, 45) == (None, 0)
    assert crop_box(350, 450, 35, 45) == (0, 0, 350, 450)


def test_too_wide_photo():
    # 169 * 35 / 45 = 131.4 -> 131, so 135 - 131 = 4 px too wide.
    assert excess_pixels(135, 169, 35, 45) == ("width", 4)


def test_too_tall_photo():
    # 100 * 45 / 35 = 128.6 -> 129, so 200 - 129 = 71 px too tall.
    assert excess_pixels(100, 200, 35, 45) == ("height", 71)


def test_difference_below_one_pixel_is_ignored():
    # 451 * 35 / 45 = 350.8 -> 351, which is the photo width already.
    assert excess_pixels(351, 451, 35, 45) == (None, 0)


def test_center_odd_width_takes_extra_from_left():
    assert split_excess(5, "width", "center") == (3, 2)


def test_center_odd_height_takes_extra_from_bottom():
    assert split_excess(5, "height", "center") == (2, 3)


def test_center_even_splits_equally():
    assert split_excess(4, "width", "center") == (2, 2)
    assert split_excess(4, "height", "center") == (2, 2)


def test_one_side_takes_everything():
    assert split_excess(5, "width", "left") == (5, 0)
    assert split_excess(5, "height", "bottom") == (0, 5)


def test_crop_box_width_default_center():
    assert crop_box(135, 169, 35, 45) == (2, 0, 133, 169)


def test_crop_box_width_sides():
    assert crop_box(135, 169, 35, 45, crop_x="left") == (4, 0, 135, 169)
    assert crop_box(135, 169, 35, 45, crop_x="right") == (0, 0, 131, 169)


def test_crop_box_height_odd_center():
    # 71 px: 35 from the top, 36 from the bottom.
    assert crop_box(100, 200, 35, 45) == (0, 35, 100, 164)


def test_crop_y_ignored_for_too_wide_photo():
    # The photo is too wide, so only crop_x matters.
    assert crop_box(135, 169, 35, 45, crop_y="top") == (2, 0, 133, 169)


def test_result_has_document_proportions():
    left, top, right, bottom = crop_box(1234, 987, 35, 45)
    width, height = right - left, bottom - top
    assert width / height == pytest.approx(35 / 45, abs=0.002)


@pytest.mark.parametrize("bad", [dict(crop_x="top"), dict(crop_y="left")])
def test_invalid_side_raises_error(bad):
    with pytest.raises(ValueError):
        crop_box(135, 169, 35, 45, **bad)


# --- crop rectangle chosen by the user -------------------------------------

from pytest import approx  # noqa: E402

from core.crop import (box_to_pixels, fit_box, largest_box,  # noqa: E402
                       region_is_valid, resize_box)

RATIO = 35 / 45


def test_largest_box_wide_image_is_full_height_and_centered():
    left, top, right, bottom = largest_box(1000, 450, RATIO)
    assert (top, bottom) == (0, 450)
    assert right - left == approx(350)
    assert left == approx(325)  # (1000 - 350) / 2


def test_largest_box_tall_image_is_full_width():
    left, top, right, bottom = largest_box(350, 1000, RATIO)
    assert (left, right) == (0, 350)
    assert bottom - top == approx(450)
    assert top == approx(275)


def test_fit_box_is_moved_back_inside_the_image():
    # center far to the right and bottom: the box must touch the right/bottom edges
    left, top, right, bottom = fit_box(990, 990, 70, RATIO, 1000, 1000)
    assert right == approx(1000)
    assert bottom == approx(1000)
    assert right - left == approx(70)


def test_fit_box_too_big_is_made_smaller():
    left, top, right, bottom = fit_box(500, 500, 5000, RATIO, 1000, 1000)
    assert bottom - top == approx(1000)
    assert (right - left) / (bottom - top) == approx(RATIO)


def test_fit_box_respects_min_width():
    left, top, right, bottom = fit_box(500, 500, 1, RATIO, 1000, 1000, min_width=20)
    assert right - left == approx(20)


def test_resize_box_keeps_anchor_and_ratio():
    # anchor = top-left corner, pointer moved right and down
    left, top, right, bottom = resize_box(100, 100, 300, 200, RATIO, 1000, 1000)
    assert (left, top) == (100, 100)
    # the pointer moved 200 px right and 100 px down; 100 px down needs only
    # 100 * 35/45 = 78 px of width, so the width follows the 200 px
    assert right - left == approx(200)
    assert (right - left) / (bottom - top) == approx(RATIO)


def test_resize_box_towards_top_left():
    left, top, right, bottom = resize_box(500, 500, 400, 300, RATIO, 1000, 1000)
    assert (right, bottom) == (500, 500)
    assert bottom - top == approx(200)  # 200 px up needs more than 100 px left


def test_resize_box_stops_at_the_image_edge():
    left, top, right, bottom = resize_box(900, 100, 5000, 5000, RATIO, 1000, 1000)
    assert right == approx(1000)
    assert right - left == approx(100)


def test_resize_box_without_room_returns_none():
    assert resize_box(1000, 500, 1200, 600, RATIO, 1000, 1000, min_width=10) is None


def test_box_to_pixels_rounds_and_stays_inside():
    assert box_to_pixels((10.4, 20.6, 45.5, 65.2), 100, 100) == (10, 21, 36, 44)
    assert box_to_pixels((-0.3, 0, 100.4, 100.2), 100, 100) == (0, 0, 100, 100)


def test_region_is_valid():
    assert region_is_valid(0, 0, 100, 100, 100, 100)
    assert not region_is_valid(1, 0, 100, 100, 100, 100)
    assert not region_is_valid(0, 0, 0, 100, 100, 100)
    assert not region_is_valid(-1, 0, 10, 10, 100, 100)
