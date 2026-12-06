"""Automatic crop: put the frame so the eyes (and the mouth) land where they are
in the template.

Pure math, no pictures (the eyes and the mouth come from core/eyes.py).

The template knows where the eyes are in the official example, as fractions of
the photo (e.g. 0.35 and 0.65 of the width, 0.51 of the height). So:
- the frame's WIDTH is chosen so the distance between the eyes is the same
  fraction of the frame as in the template (frame width = eye distance / 0.30),
- the frame's POSITION is chosen so the point between the eyes lands on the
  template's point between the eyes.
The height follows from the document's proportions.

With the mouth too (a triangle: two eyes and the mouth), the face's HEIGHT also
counts: the distance from the eye line down to the lips gives a second frame width
(that distance / the template's one). The frame uses the average of both, and is
placed so the eye line and the lip line are, on average, where the template has
them. When the two widths differ by more than MOUTH_TOLERANCE, the mouth was
probably found wrong, so only the eyes count.
"""

from collections import namedtuple
import math

from core import crop

MOUTH_TOLERANCE = 0.2  # 20%
MAX_TILT = 5           # degrees: a more tilted head lowers the score
# The frame had to be made smaller than the template asks for by more than this
# (the face is too big for the photo): the eyes cannot land in their place.
MAX_SMALLER = 0.03     # 3%
# The frame had to be moved (the face is near the photo's edge), as a part of
# the frame's height: up to SMALL_SHIFT is not visible, up to MAX_SHIFT is a bit
# off, more means the eyes are clearly not in their place.
SMALL_SHIFT = 0.03
MAX_SHIFT = 0.10
# What a frame that cannot be put where the template wants it costs.
MISPLACED_PENALTY = 2.5

# The result of fit_to_face():
#   box        - (left, top, right, bottom) inside the photo
#   exact      - the frame is exactly where the template wants it
#   used_mouth - the mouth helped to set the frame
#   smaller    - how much smaller the frame had to be made (0.1 = 10%)
#   shift      - how far it had to be moved, as a part of its height
Fit = namedtuple("Fit", "box exact used_mouth smaller shift")


def lip_line(template_mouth):
    """The y of the line between the lips in the template: where its corners are
    (the leftmost and the rightmost point of the mouth outline)."""
    left = min(template_mouth, key=lambda point: point[0])
    right = max(template_mouth, key=lambda point: point[0])
    return (left[1] + right[1]) / 2


def mouth_distance(template, ratio):
    """How far the lips are below the eye line, as a multiple of the eye distance,
    in the template (for core/eyes.find_eyes, so it knows where to look)."""
    (tlx, tly), (trx, try_) = sorted(template["eyes"])
    eye_distance = ((trx - tlx) ** 2 + ((try_ - tly) / ratio) ** 2) ** 0.5
    return (lip_line(template["mouth"]) - (tly + try_) / 2) / ratio / eye_distance


def face_box(left_eye, right_eye, mouth_y, template, ratio):
    """The frame from the eyes and (if given) the mouth; may reach outside the photo.

    Returns (box, used_mouth): box is (left, top, right, bottom); used_mouth is
    False when there was no mouth or it did not agree with the eyes.
    """
    left, top, right, bottom = eye_box(left_eye, right_eye, template["eyes"], ratio)
    width = right - left
    mouth_width = _mouth_width(left_eye, right_eye, mouth_y, template, ratio)
    if mouth_width is None or abs(mouth_width / width - 1) > MOUTH_TOLERANCE:
        return (left, top, right, bottom), False

    (tlx, tly), (trx, try_) = sorted(template["eyes"])
    template_eye_y = (tly + try_) / 2
    template_lip_y = lip_line(template["mouth"])
    eye_y = (left_eye[1] + right_eye[1]) / 2
    width = (width + mouth_width) / 2
    height = width / ratio
    middle_x = (left_eye[0] + right_eye[0]) / 2
    left = middle_x - (tlx + trx) / 2 * width
    # Put the eye line and the lip line where the template has them, on average.
    top = ((eye_y - template_eye_y * height) + (mouth_y - template_lip_y * height)) / 2
    return (left, top, left + width, top + height), True


def _mouth_width(left_eye, right_eye, mouth_y, template, ratio):
    """The frame width the eye-to-lips distance asks for, or None without a mouth."""
    if mouth_y is None:
        return None
    (tlx, tly), (trx, try_) = sorted(template["eyes"])
    # The template's eye-to-lips distance as a part of the frame WIDTH.
    template_drop = (lip_line(template["mouth"]) - (tly + try_) / 2) / ratio
    drop = mouth_y - (left_eye[1] + right_eye[1]) / 2
    if template_drop <= 0 or drop <= 0:
        return None
    return drop / template_drop


def mouth_mismatch(left_eye, right_eye, mouth_y, template, ratio):
    """How much the eyes and the mouth disagree about the frame size (0.1 = 10%),
    or None without a usable mouth."""
    mouth_width = _mouth_width(left_eye, right_eye, mouth_y, template, ratio)
    if mouth_width is None:
        return None
    left, _, right, _ = eye_box(left_eye, right_eye, template["eyes"], ratio)
    return abs(mouth_width / (right - left) - 1)


def tilt(left_eye, right_eye):
    """How much the head is tilted, in degrees (0 = the eyes are level)."""
    return math.degrees(math.atan2(right_eye[1] - left_eye[1], right_eye[0] - left_eye[0]))


def fit_score(eyes_found, mismatch, smaller=0.0, shift=0.0, tilt_degrees=0.0):
    """A mark for the automatic crop, 1-5 in half steps (5 = everything found and fits).

    It looks at the result: a frame that cannot be put where the template wants
    it (the face too big for the photo, or far at its edge) costs the most,
    because then the eyes are not in their place however well they were found.

    eyes_found   - 2, 1 (one guessed) or 0 (both guessed from the face)
    mismatch     - mouth_mismatch(): None = no mouth
    smaller      - Fit.smaller: how much the frame had to be made smaller
    shift        - Fit.shift: how far the frame had to be moved
    tilt_degrees - tilt(): the frame is not rotated, so a tilted head counts
    """
    score = 5.0 - {2: 0, 1: 1, 0: 1.5}[eyes_found]
    if mismatch is None or mismatch > MOUTH_TOLERANCE:
        score -= 1      # the mouth was not found or not used
    elif mismatch > MOUTH_TOLERANCE / 2:
        score -= 0.5    # used, but eyes and mouth disagree a bit
    if smaller > MAX_SMALLER or shift > MAX_SHIFT:
        score -= MISPLACED_PENALTY
    elif shift > SMALL_SHIFT:
        score -= 0.5
    if abs(tilt_degrees) > MAX_TILT:
        score -= 0.5
    return max(1.0, score)


def eye_box(left_eye, right_eye, template_eyes, ratio):
    """The frame (left, top, right, bottom) in photo pixels, may reach outside the photo.

    left_eye, right_eye - (x, y) on the photo
    template_eyes       - [(x, y), (x, y)] fractions from the template's "eyes"
    ratio               - document width / height
    """
    (tlx, tly), (trx, try_) = sorted(template_eyes)
    template_distance = ((trx - tlx) ** 2 + ((try_ - tly) / ratio) ** 2) ** 0.5
    eye_distance = ((right_eye[0] - left_eye[0]) ** 2
                    + (right_eye[1] - left_eye[1]) ** 2) ** 0.5
    if template_distance <= 0 or eye_distance <= 0:
        raise ValueError("The eyes must be apart")

    width = eye_distance / template_distance
    height = width / ratio
    # The point between the eyes: on the photo and in the template.
    middle_x = (left_eye[0] + right_eye[0]) / 2
    middle_y = (left_eye[1] + right_eye[1]) / 2
    left = middle_x - (tlx + trx) / 2 * width
    top = middle_y - (tly + try_) / 2 * height
    return (left, top, left + width, top + height)


def fit_to_face(left_eye, right_eye, mouth_y, template, ratio, img_w, img_h):
    """Like fit_to_eyes(), with the mouth too. Returns a Fit (see above)."""
    wanted, used_mouth = face_box(left_eye, right_eye, mouth_y, template, ratio)
    box, exact = _inside(wanted, ratio, img_w, img_h)
    smaller, shift = misplacement(wanted, box)
    return Fit(box, exact, used_mouth, smaller, shift)


def misplacement(wanted, box):
    """How far the frame inside the photo is from the wanted one.

    Returns (smaller, shift): how much smaller it is (0.1 = 10%) and how far
    its center moved, as a part of the wanted frame's height.
    """
    wanted_w, wanted_h = wanted[2] - wanted[0], wanted[3] - wanted[1]
    smaller = max(0.0, 1 - (box[2] - box[0]) / wanted_w)
    shift_x = ((box[0] + box[2]) - (wanted[0] + wanted[2])) / 2
    shift_y = ((box[1] + box[3]) - (wanted[1] + wanted[3])) / 2
    return smaller, math.hypot(shift_x, shift_y) / wanted_h


def _inside(wanted, ratio, img_w, img_h):
    """The wanted frame kept inside the photo; exact = it did not have to change."""
    box = crop.fit_box((wanted[0] + wanted[2]) / 2, (wanted[1] + wanted[3]) / 2,
                       wanted[2] - wanted[0], ratio, img_w, img_h)
    return box, all(abs(a - b) < 0.5 for a, b in zip(box, wanted))


def fit_to_eyes(left_eye, right_eye, template_eyes, ratio, img_w, img_h):
    """The frame for the eyes, kept inside the photo.

    Returns (box, exact): box is (left, top, right, bottom); exact is False when
    the photo is too small or the face too close to its edge, so the frame had to
    be made smaller or moved (the eyes are then not exactly where the template has them).
    """
    return _inside(eye_box(left_eye, right_eye, template_eyes, ratio), ratio, img_w, img_h)
