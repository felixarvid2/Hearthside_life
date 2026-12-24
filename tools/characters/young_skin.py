#!/usr/bin/env python3
"""Skin textures with the painted grown-up make-up taken out (Pillow + NumPy, no Blender).

  python3 tools/characters/young_skin.py            writes <id>_skin_young.jpg and <id>_skin_soft.jpg for both bodies

Quaternius paints muscles, a beard shadow, eye sockets and eye shadow into the base colour, which a reshaped surface cannot hide.
Every skin texel's brightness is pulled toward one level (`keep` of the difference stays); its tint (lips, cheeks, nails) stays at
`tint`. The face takes its own `face_keep`. The dark underwear is left alone. Size, layout and mean tone match skin_base.png, so
BodyPresetDef.skinGain still holds.
"""
import os
import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
W = np.array([0.2126, 0.7152, 0.0722])
# the head's island in the texture: x, y, width, height as fractions
FACE = {"ubc_male": (0.0, 0.0, 0.355, 0.345), "ubc_female": (0.0, 0.0, 0.365, 0.335)}
SPECS = {"young": dict(keep=0.12, face_keep=0.05, tint=0.6, face_tint=0.55), "soft": dict(keep=0.42, face_keep=0.3, tint=0.85, face_tint=0.85)}


def ramp(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def make(body, kind):
    s = SPECS[kind]
    src = Image.open(f"{ROOT}/authoring/characters/bodies/{body}/skin_base.png").convert("RGB")
    rgb = np.asarray(src, dtype=np.float64) / 255
    h, w, _ = rgb.shape
    lum = rgb @ W
    skin = ramp(0.3, 0.42, lum)
    # lips, brow lines and nostrils are darker than 0.42 at places on the painted face: all of the face is skin
    yy, xx = np.mgrid[0:h, 0:w]; u, v = xx / w, yy / h
    fx, fy, fw, fh = FACE[body]
    face = ramp(fx - 0.02, fx, u) * ramp(fx + fw, fx + fw - 0.03, u) * ramp(fy + fh, fy + fh - 0.03, v)
    level = float(np.median(lum[lum > 0.45]))
    keep = s["keep"] + (s["face_keep"] - s["keep"]) * face
    tint = s["tint"] + (s["face_tint"] - s["tint"]) * face
    grey = (level + (lum - level) * keep)[:, :, None]
    chroma = rgb / np.maximum(lum, 0.05)[:, :, None]
    mean = np.median(chroma[lum > 0.45], axis=0)
    out = grey * (mean + (chroma - mean) * tint[:, :, None])
    out = out * skin[:, :, None] + rgb * (1 - skin[:, :, None])
    im = Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))
    path = f"{ROOT}/public/assets/characters/modular/bodies/{body}_skin_{kind}.jpg"
    im.save(path, quality=90)
    print(path, "level", round(level, 3))


for b in FACE:
    for k in SPECS:
        make(b, k)
