"""Tests for units, formats and the config file."""

import pytest

from core import config, formats, units


def test_inch_to_mm():
    assert units.to_mm(1, "in") == 25.4
    assert units.from_mm(50.8, "in") == pytest.approx(2)


def test_mm_to_px():
    assert units.mm_to_px(25.4, 300) == 300
    assert units.mm_to_px(35, 300) == 413  # 413.39 -> 413


def test_unknown_unit_raises_error():
    with pytest.raises(ValueError):
        units.to_mm(1, "foot")


def test_paper_in_inches_converted_to_mm():
    paper = formats.PAPERS["4x6in"]
    assert paper.width_mm == pytest.approx(101.6)
    assert paper.height_mm == pytest.approx(152.4)


def test_custom_size_uses_given_unit():
    doc = formats.find_document("1,5x2", "in")
    assert doc.size.width_mm == pytest.approx(38.1)
    assert doc.size.height_mm == pytest.approx(50.8)


def test_named_document_ignores_unit():
    # "35x45" is in the list, so it is always 35x45 mm, even when the unit is inches.
    doc = formats.find_document("35x45", "in")
    assert doc.size.width_mm == 35


@pytest.mark.parametrize("text", ["35", "axb", "0x45", "35x45x10"])
def test_bad_size_text_raises_error(text):
    with pytest.raises(ValueError):
        formats.parse_size(text, "mm")


def test_config_defaults_when_file_missing(tmp_path):
    # tmp_path is a temporary directory that pytest creates for each test.
    assert config.load_config(tmp_path / "config.json")["unit"] == "mm"


def test_config_defaults_for_crop(tmp_path):
    cfg = config.load_config(tmp_path / "config.json")
    assert (cfg["crop_x"], cfg["crop_y"]) == ("center", "center")


def test_saved_settings_are_remembered(tmp_path):
    path = tmp_path / "config.json"
    config.save_settings({"unit": "in"}, path)
    config.save_settings({"crop_y": "top"}, path)
    cfg = config.load_config(path)
    assert cfg["unit"] == "in"        # the earlier change is kept
    assert cfg["crop_y"] == "top"
    assert cfg["crop_x"] == "center"  # not changed, so still the default


@pytest.mark.parametrize("bad", [{"unit": "foot"}, {"crop_x": "top"}, {"colour": "red"},
                                 {"min_dpi": -1}, {"min_dpi": "300"}, {"min_dpi": True}])
def test_invalid_setting_raises_error(tmp_path, bad):
    with pytest.raises(ValueError):
        config.save_settings(bad, tmp_path / "config.json")


def test_hand_edited_wrong_value_is_detected(tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"crop_y": "middle"}')
    with pytest.raises(ValueError):
        config.load_config(path)


def test_min_dpi_is_saved_as_number(tmp_path):
    path = tmp_path / "config.json"
    config.save_settings({"min_dpi": 200}, path)
    assert config.load_config(path)["min_dpi"] == 200
