"""Tests for resolution checks and matching photo sizes."""

import pytest

from core.quality import common_size, effective_dpi


def test_effective_dpi_of_300_dpi_photo():
    # 35 mm at 300 DPI = 413.4 px, 45 mm = 531.5 px
    assert effective_dpi(413, 531, 35, 45) == pytest.approx(299.7, abs=0.1)


def test_effective_dpi_takes_lower_direction():
    assert effective_dpi(827, 531, 35, 45) == pytest.approx(effective_dpi(413, 531, 35, 45))


def test_common_size_smallest_and_largest():
    sizes = [(700, 900), (350, 450), (1400, 1800)]
    assert common_size(sizes, "smallest") == (350, 450)
    assert common_size(sizes, "largest") == (1400, 1800)
    assert common_size(sizes, "none") is None


def test_common_size_unknown_mode_raises_error():
    with pytest.raises(ValueError):
        common_size([(1, 1)], "medium")
