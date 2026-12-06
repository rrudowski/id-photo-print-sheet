"""Tests for the default output file name."""

from datetime import datetime

from cli.make_sheet import default_output_path

NOW = datetime(2026, 11, 6, 14, 32)


def test_name_has_photo_name_and_date(tmp_path):
    path = default_output_path(["scans/photo.png"], NOW, tmp_path)
    assert path == tmp_path / "photo_20261106-1432.jpg"  # always .jpg


def test_existing_file_gets_a_number(tmp_path):
    (tmp_path / "photo_20261106-1432.jpg").touch()    # touch() creates an empty file
    (tmp_path / "photo_20261106-1432-2.jpg").touch()
    path = default_output_path(["photo.jpg"], NOW, tmp_path)
    assert path == tmp_path / "photo_20261106-1432-3.jpg"


def test_several_photos_join_names(tmp_path):
    path = default_output_path(["anna.jpg", "scans/jan.png"], NOW, tmp_path)
    assert path == tmp_path / "anna+jan_20261106-1432.jpg"
