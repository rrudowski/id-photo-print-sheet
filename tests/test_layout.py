"""Sheet geometry tests. Run with: pytest"""

import pytest

from core.layout import (compute_layout, count_in_line, cut_lines_px,
                         positions_px, resolve_align, assign_people)


def test_35x45_on_10x15_gives_8_copies():
    result = compute_layout(100, 150, 35, 45)
    assert result.count == 8
    assert result.orientation == "landscape"  # 4x2 fits in landscape
    assert (result.columns, result.rows) == (4, 2)


def test_with_gap_2mm_still_8_copies():
    # 4*35 + 3*2 = 146 <= 150, 2*45 + 2 = 92 <= 100
    assert compute_layout(100, 150, 35, 45, gap=2).count == 8


def test_forced_portrait_gives_fewer_copies():
    result = compute_layout(100, 150, 35, 45, orientation="portrait")
    assert result.orientation == "portrait"
    assert result.count == 6  # 2 columns x 3 rows


def test_paper_given_landscape_is_handled_same_way():
    # The order of paper dimensions does not matter.
    assert compute_layout(150, 100, 35, 45).count == 8


def test_exact_fit_counts_despite_float_rounding():
    assert count_in_line(150, 50, 0) == 3
    assert count_in_line(0.3, 0.1, 0) == 3  # 0.1 + 0.1 + 0.1 != 0.3 in floating point


def test_grid_is_centered():
    result = compute_layout(100, 150, 35, 45)
    # A 140x90 grid on 150x100 paper -> 5 mm on each side.
    assert result.positions[0] == pytest.approx((5, 5))
    last_x, last_y = result.positions[-1]
    assert last_x + 35 == pytest.approx(145)
    assert last_y + 45 == pytest.approx(95)


def test_margin_reduces_copies():
    # 10 mm margin leaves 130x80 -> landscape 3x1, portrait 2x2 -> 4 copies.
    result = compute_layout(100, 150, 35, 45, margin=10)
    assert result.count == 4


def test_photo_larger_than_paper_raises_error():
    with pytest.raises(ValueError):
        compute_layout(100, 150, 200, 300)


def test_huge_gap_leaves_single_copy():
    # The gap is only between photos, so a single photo always fits.
    result = compute_layout(100, 150, 35, 45, gap=200)
    assert result.count == 1


def test_huge_margin_raises_error():
    with pytest.raises(ValueError):
        compute_layout(100, 150, 35, 45, margin=40)


@pytest.mark.parametrize("bad", [
    dict(gap=-1),
    dict(margin=-1),
    dict(orientation="diagonal"),
    dict(align="auto"),
    dict(align="middle"),
])
def test_invalid_parameters_raise_error(bad):
    with pytest.raises(ValueError):
        compute_layout(100, 150, 35, 45, **bad)



def test_positions_in_pixels():
    result = compute_layout(100, 150, 35, 45)
    # 5 mm at 300 DPI = 59.06 px -> 59
    assert positions_px(result, 300)[0] == (59, 59)


def test_cut_lines_skip_lines_outside_sheet():
    # Photo exactly the size of the paper: lines fall outside the sheet.
    result = compute_layout(35, 45, 35, 45)
    assert cut_lines_px(result, 300) == ([], [])


def test_corner_puts_grid_in_top_left():
    result = compute_layout(100, 150, 35, 45, align="corner")
    assert result.positions[0] == (0, 0)


def test_corner_respects_margin():
    result = compute_layout(100, 150, 35, 45, margin=3, align="corner")
    assert result.positions[0] == (3, 3)


def test_center_x_centers_only_horizontally():
    # 4 x 35 = 140 on 150 mm -> 5 mm left; vertically at the top.
    result = compute_layout(100, 150, 35, 45, align="center-x")
    assert result.positions[0] == pytest.approx((5, 0))


def test_center_y_centers_only_vertically():
    # 2 x 45 = 90 on 100 mm -> 5 mm top; horizontally at the left.
    result = compute_layout(100, 150, 35, 45, align="center-y")
    assert result.positions[0] == pytest.approx((0, 5))


@pytest.mark.parametrize("gap, cut_lines, expected", [
    (0, False, "corner"),   # one solid block -> corner
    (2, False, "center"),
    (0, True, "center"),
])
def test_auto_align(gap, cut_lines, expected):
    assert resolve_align("auto", gap, cut_lines) == expected


def test_explicit_align_is_not_changed():
    assert resolve_align("center-y", 0, False) == "center-y"


def test_photos_without_gap_touch_exactly_in_pixels():
    # 35 mm = 413.39 px. Rounding each position separately would give
    # x = 0, 413, 827 (a 1 px hole at 826). Stepping by 413 px avoids it.
    result = compute_layout(100, 150, 35, 45, align="corner")
    xs = sorted({x for x, y in positions_px(result, 300)})
    assert xs == [0, 413, 826, 1239]


def test_one_person_gets_all_places():
    assert assign_people(4, 2, 1) == [0] * 8


def test_two_people_get_left_and_right_half():
    # Positions are row by row: top row first, then bottom row.
    assert assign_people(4, 2, 2) == [0, 0, 1, 1,
                                      0, 0, 1, 1]


def test_three_people_first_ones_get_extra_copies():
    owners = assign_people(4, 2, 3)
    assert [owners.count(p) for p in range(3)] == [3, 3, 2]
    # Filled column by column, from left to right.
    assert owners == [0, 0, 1, 2,
                      0, 1, 1, 2]


def test_too_many_people_raises_error():
    with pytest.raises(ValueError):
        assign_people(4, 2, 9)
