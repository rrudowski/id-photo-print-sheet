import pytest

from core import presets


def test_no_file_means_no_presets(tmp_path):
    assert presets.load_presets(tmp_path / "none.json") == {}


def test_add_load_and_delete(tmp_path):
    path = tmp_path / "presets.json"
    presets.add_preset(path, "  b 2x2  ", {"document": "2x2in", "cut-lines": True})
    presets.add_preset(path, "A 35x45", {"document": "35x45", "gap": 1.5})
    loaded = presets.load_presets(path)
    # names are trimmed and sorted (case ignored)
    assert list(loaded) == ["A 35x45", "b 2x2"]
    assert loaded["b 2x2"] == {"document": "2x2in", "cut-lines": True}

    presets.delete_preset(path, "A 35x45")
    presets.delete_preset(path, "not there")
    assert list(presets.load_presets(path)) == ["b 2x2"]


def test_same_name_replaces(tmp_path):
    path = tmp_path / "presets.json"
    presets.add_preset(path, "x", {"dpi": 300})
    presets.add_preset(path, "x", {"dpi": 600})
    assert presets.load_presets(path) == {"x": {"dpi": 600}}


def test_empty_name(tmp_path):
    with pytest.raises(ValueError, match="empty"):
        presets.add_preset(tmp_path / "p.json", "   ", {})


def test_broken_file(tmp_path):
    path = tmp_path / "presets.json"
    path.write_text("not json")
    with pytest.raises(ValueError, match="Cannot read"):
        presets.load_presets(path)


def test_suggest_name():
    assert presets.suggest_name("pl-id-35x45", "35x45 mm", "10x15") == "PL 35x45 mm on 10x15"
    assert presets.suggest_name(None, "2x2 in", "A4", on="na") == "2x2 in na A4"
