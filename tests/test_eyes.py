from pathlib import Path

import pytest
from PIL import Image

from core import autofit, eyes, haar

DATA = Path(__file__).parent / "data"


# --- core/haar.py: the building blocks ---

def test_integral_image_sums_rectangles():
    gray = [1, 2, 3,
            4, 5, 6]
    sums, squares = haar.integral_images(gray, 3, 2)
    stride = 4
    # the whole picture: bottom-right corner of the integral image
    assert sums[2 * stride + 3] == 21
    assert squares[2 * stride + 3] == sum(v * v for v in gray)
    # rectangle x 1-2, y 1 (values 5, 6) with four lookups
    a, b, c, d = 1 * stride + 1, 1 * stride + 3, 2 * stride + 1, 2 * stride + 3
    assert sums[d] - sums[b] - sums[c] + sums[a] == 11


def test_group_rectangles_merges_close_ones_and_drops_lonely():
    close = [(10, 10, 20, 20), (11, 10, 20, 20), (10, 11, 21, 21), (12, 12, 20, 20)]
    lonely = [(100, 100, 20, 20)]
    groups = haar.group_rectangles(close + lonely, min_neighbors=2)
    assert len(groups) == 1
    x, y, w, h, neighbors = groups[0]
    assert neighbors == 4 and (x, y) == (11, 11)


def test_resize_and_crop_gray():
    gray = [0, 0, 100, 100,
            0, 0, 100, 100]
    assert haar.resize_gray(gray, 4, 2, 2, 1) == [0, 100]
    assert haar.crop_gray(gray, 4, 1, 0, 2, 2) == [0, 100, 0, 100]


def test_cascade_files_load():
    face = haar.Cascade(eyes.MODELS_DIR / eyes.FACE_MODEL)
    assert (face.width, face.height) == (24, 24)
    assert len(face.stages) > 10


# --- core/eyes.py on a real photo (public domain NASA portrait) ---

def test_finds_both_eyes():
    image = Image.open(DATA / "astronaut.png").convert("L")
    result = eyes.find_eyes(list(image.get_flattened_data()), image.width, image.height)
    assert result.found == 2
    # measured by hand on the picture: pupils at about (80, 76) and (113, 77)
    assert result.left == pytest.approx((80, 76), abs=4)
    assert result.right == pytest.approx((113, 77), abs=4)


def test_progress_goes_forward_to_the_end():
    image = Image.open(DATA / "astronaut.png").convert("L")
    reports = []
    eyes.find_eyes(list(image.get_flattened_data()), image.width, image.height,
                   progress=lambda part, step: reports.append((part, step)))
    parts = [part for part, _ in reports]
    assert parts == sorted(parts)          # never goes back
    assert parts[0] == 0 and parts[-1] == 1
    steps = [step for _, step in reports]
    assert steps[0] == eyes.STEP_FACE and eyes.STEP_EYES in steps
    assert len(reports) > 10               # the bar moves often, not in one jump


def test_no_face():
    flat = [128] * (80 * 100)
    assert eyes.find_eyes(flat, 80, 100) is None


# --- core/autofit.py ---

TEMPLATE_EYES = [(0.35, 0.5), (0.65, 0.5)]  # eyes 0.30 of the width apart


def test_eye_distance_sets_the_frame_width():
    # eyes 60 px apart -> frame 200 px wide (60 / 0.30), square document
    box = autofit.eye_box((170, 300), (230, 300), TEMPLATE_EYES, ratio=1.0)
    assert box == pytest.approx((100, 200, 300, 400))


def test_eyes_land_on_the_template_eyes():
    ratio = 35 / 45
    left_eye, right_eye = (412.0, 520.0), (530.0, 516.0)
    template = [(0.3467, 0.5098), (0.6533, 0.5098)]
    left, top, right, bottom = autofit.eye_box(left_eye, right_eye, template, ratio)
    width, height = right - left, bottom - top
    assert width / height == pytest.approx(ratio)
    # the point between the eyes is where the template has it
    assert (left + 0.5 * width, top + 0.5098 * height) == pytest.approx((471, 518))


def test_fit_inside_the_photo():
    # the face is near the top edge: the frame is moved down and is not exact
    box, exact = autofit.fit_to_eyes((170, 30), (230, 30), TEMPLATE_EYES, 1.0, 1000, 1000)
    assert box == pytest.approx((100, 0, 300, 200))
    assert not exact
    box, exact = autofit.fit_to_eyes((170, 300), (230, 300), TEMPLATE_EYES, 1.0, 1000, 1000)
    assert exact


def test_eyes_in_one_place():
    with pytest.raises(ValueError, match="apart"):
        autofit.eye_box((5, 5), (5, 5), TEMPLATE_EYES, 1.0)


# --- the mouth ---

def test_finds_the_mouth():
    image = Image.open(DATA / "astronaut.png").convert("L")
    result = eyes.find_eyes(list(image.get_flattened_data()), image.width, image.height,
                            mouth_distance=1.03)
    # measured by hand: the upper lip (she smiles) at about y = 106
    assert result.mouth == pytest.approx(106, abs=4)


def test_mouth_is_a_dark_line_and_flat_skin_has_none():
    width, height = 100, 120
    skin = [180] * (width * height)
    lips = list(skin)
    for x in range(30, 70):
        lips[80 * width + x] = 60  # a dark line at y = 80
    eye_l, eye_r = (35, 40), (65, 40)  # 30 px apart, the lips 40 px lower = 1.33
    assert eyes.find_mouth(lips, width, height, eye_l, eye_r, 1.33) == pytest.approx(80.5)
    assert eyes.find_mouth(skin, width, height, eye_l, eye_r, 1.33) is None


TEMPLATE = {"eyes": [(0.35, 0.5), (0.65, 0.5)],            # 0.30 of the width apart
            "mouth": [(0.4, 0.8), (0.5, 0.78), (0.6, 0.8), (0.5, 0.83)]}  # lips at 0.8


def test_mouth_distance_from_the_template():
    # square document: the lips are 0.3 of the height below the eyes = 1.0 x eye distance
    assert autofit.mouth_distance(TEMPLATE, 1.0) == pytest.approx(1.0)


def test_eyes_and_mouth_set_the_frame_together():
    # eyes 60 px apart -> 200 px; eyes to lips 66 px -> 220 px; average 210
    box, used = autofit.face_box((170, 300), (230, 300), 366, TEMPLATE, 1.0)
    assert used
    left, top, right, bottom = box
    assert right - left == pytest.approx(210)
    # the eye line and the lip line are, on average, where the template has them
    eye_error = 300 - (top + 0.5 * 210)
    lip_error = 366 - (top + 0.8 * 210)
    assert eye_error == pytest.approx(-lip_error)


def test_score():
    assert autofit.fit_score(2, 0.02) == 5
    assert autofit.fit_score(2, 0.15) == 4.5                   # eyes and mouth differ a bit
    assert autofit.fit_score(2, None) == 4                     # no mouth
    assert autofit.fit_score(2, 0.3) == 4                      # the mouth did not fit
    assert autofit.fit_score(1, 0.02, tilt_degrees=7) == 3.5   # one eye guessed, head tilted
    assert autofit.fit_score(0, 0.02) == 3.5                   # guessed, but the mouth agrees
    assert autofit.fit_score(2, 0.02, shift=0.05) == 4.5       # moved a little at the edge
    # the frame cannot be put where the template wants it: the eyes are off
    assert autofit.fit_score(2, 0.02, smaller=0.4) == 2.5      # face too big for the photo
    assert autofit.fit_score(2, 0.02, shift=0.15) == 2.5       # moved far
    assert autofit.fit_score(0, None, smaller=0.4) == 1        # never below 1


def test_frame_made_smaller_or_moved_is_measured():
    template = {"eyes": TEMPLATE_EYES, "mouth": [(0.4, 0.8), (0.6, 0.8)]}
    # fits inside: nothing changed
    fit = autofit.fit_to_face((170, 300), (230, 300), None, template, 1.0, 1000, 1000)
    assert fit.exact and fit.smaller == 0 and fit.shift == 0
    # 200 px frame wanted, the photo is only 150 px high: 25% smaller
    fit = autofit.fit_to_face((170, 75), (230, 75), None, template, 1.0, 1000, 150)
    assert fit.smaller == pytest.approx(0.25)
    # near the top edge: moved down by 70 px of 200 = 35%
    fit = autofit.fit_to_face((170, 30), (230, 30), None, template, 1.0, 1000, 1000)
    assert fit.smaller == 0 and fit.shift == pytest.approx(0.35)


def test_tilt_and_mismatch():
    assert autofit.tilt((0, 0), (10, 0)) == 0
    assert autofit.tilt((0, 0), (10, 10)) == pytest.approx(45)
    # eyes ask for 200 px, lips 66 px lower ask for 220 px: 10% apart
    assert autofit.mouth_mismatch((170, 300), (230, 300), 366, TEMPLATE, 1.0) == pytest.approx(0.1)
    assert autofit.mouth_mismatch((170, 300), (230, 300), None, TEMPLATE, 1.0) is None


def test_a_mouth_that_does_not_fit_the_eyes_is_ignored():
    # lips 120 px below the eyes would need a 400 px frame, the eyes say 200: ignored
    box, used = autofit.face_box((170, 300), (230, 300), 420, TEMPLATE, 1.0)
    assert not used
    assert box == pytest.approx(autofit.eye_box((170, 300), (230, 300), TEMPLATE["eyes"], 1.0))
