# Face and eye detection data

Trained Haar cascades from OpenCV, used by `core/haar.py` and `core/eyes.py`
(pure Python, no OpenCV needed) for "Fit to the eyes" / `--auto-fit`.

| File | What it finds | Source |
|---|---|---|
| `haarcascade_frontalface_default.xml` | faces from the front (24x24 window) | https://github.com/opencv/opencv/blob/4.x/data/haarcascades/haarcascade_frontalface_default.xml |
| `haarcascade_eye.xml` | eyes (20x20 window) | https://github.com/opencv/opencv/blob/4.x/data/haarcascades/haarcascade_eye.xml |

Downloaded on 2026-12-03, unchanged. They are under the Intel License Agreement
For Open Source Computer Vision Library (a BSD-style license, compatible with the GPL);
its full text is at the top of each file and must stay there.
