import json

import pytest

from core import formats, templates


@pytest.mark.parametrize("name", list(formats.DOCUMENT_TEMPLATES))
def test_every_document_template_loads(name):
    template = templates.load_template(name)
    # the template was made for a photo of the same size as its document
    document = formats.DOCUMENTS[formats.DOCUMENT_TEMPLATES[name].document]
    key = "document_mm" if document.size.unit == "mm" else "document_in"
    assert template[key] == [document.size.width, document.size.height]


@pytest.mark.parametrize("name", ["pl-id-35x45", "us-2x2in"])
def test_template_eyes_are_level_and_centered(name):
    template = templates.load_template(name)
    (left_x, left_y), (right_x, right_y) = template["eyes"]
    assert left_x < 0.5 < right_x
    assert abs(left_y - right_y) < 0.02
    anchors = template["anchors"]
    assert anchors["head_top_y"] < anchors["eye_line_y"] < anchors["chin_y"]


def test_missing_template(tmp_path):
    with pytest.raises(ValueError, match="not found"):
        templates.load_template("nothing", folder=tmp_path)


def test_point_outside_the_photo(tmp_path):
    shapes = {key: [[0.5, 0.5]] for key in list(templates.SHAPES) + ["eyes"]}
    shapes["mouth"] = [[0.5, 1.5]]
    (tmp_path / "bad.json").write_text(json.dumps(shapes))
    with pytest.raises(ValueError, match="outside"):
        templates.load_template("bad", folder=tmp_path)


def test_to_box():
    assert templates.to_box([(0, 0), (0.5, 1)], (10, 20, 110, 220)) == [(10, 20), (60, 220)]
