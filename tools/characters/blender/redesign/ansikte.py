"""Evens out painted shadows in the young faces: the grey field between nose and mouth that reads as a moustache, and for F_child and F_teen
the dark patches along the jaw that read as a second chin. Only the skin image changes; lips, nostrils, nose and freckles stay."""
import bpy
import numpy as np
import surface

YOUNG = ("F_baby", "F_child", "F_teen", "M_baby", "M_child", "M_teen"); CHIN = ("F_child", "F_teen")


def step(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def blur(a, s):
    """Gaussian along both axes of the image, by FFT."""
    h, w = a.shape[:2]; k = np.exp(-2 * (np.pi * s) ** 2 * (np.fft.fftfreq(h)[:, None] ** 2 + np.fft.rfftfreq(w)[None] ** 2)); a3 = a.reshape(h, w, -1)
    return np.dstack([np.fft.irfft2(np.fft.rfft2(a3[..., c]) * k, (h, w)) for c in range(a3.shape[2])]).reshape(a.shape)


def clean(fid):
    b = bpy.data.objects[fid + "_Kropp"]; me = b.data; slot = next(i for i, m in enumerate(me.materials) if "Skin" in m.name); me.uv_layers.active = me.uv_layers["UVMap"]; im = bpy.data.images[fid + "_hud"]; n = im.size[0]
    a = np.empty(n * n * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(n, n, 4); C = a[..., :3].astype(float); P, N, M = surface.raster(me, slot, n); x, y, z = P[..., 0], P[..., 1], P[..., 2]
    U, V = np.meshgrid((np.arange(n) + .5) / n, (np.arange(n) + .5) / n); face = M & (V > .655) & (U < .365)
    red = C[..., 0] / np.maximum(C[..., 1], .02); mid = face & (np.abs(U - .184) < .055) & (V > .70) & (V < .762); lip = mid & (red > 1.52); lx, lz = x[lip], z[lip]
    cx = np.median(lx); hw = np.percentile(np.abs(lx - cx), 97); z0, z1 = np.percentile(lz, [3, 97]); vs = V[lip]; v0, v1 = np.percentile(vs, [3, 97]); print("FACE", fid, "lips x %.4f half %.4f z %.4f-%.4f v %.3f-%.3f texels %d" % (cx, hw, z0, z1, v0, v1, lip.sum()))
    L = C.mean(2); hole = face & (np.abs(U - .184) < .035) & (V > .758) & (V < .785) & (L < .42)
    keep = np.clip(blur((mid & (red > 1.44) & (V > v0 - .006) & (V < v1 + .004) | hole).astype(float), 2.2) * 1.9, 0, 1); d = np.abs(U - .184)
    under = .017 * np.sqrt(np.clip(1 - (d / .031) ** 2, 0, 1)); keep = np.maximum(keep, blur((face & (V < v0 + .004) & (V > v0 - under) & (d < .031)).astype(float), 5))     # the lower lip is as pale as the skin, so it is kept by place
    # the moustache: from just under the nose to the lips and out past the corners of the mouth, then round the mouth to the chin
    n0 = .776 if fid[0] == "F" else .769; nose = n0 + (.785 - n0) * step(.029, .042, d); W = step(nose, nose - .012, V) * step(v0 - .045, v0 - .015, V) * step(.098, .058, d) * face
    good = face & (V > v0 - .02) & (V < .80) & (d > .062) & (d < .115); s = 60; g = good.astype(float); T = blur(C * g[..., None], s) / np.maximum(blur(g, s), 1e-4)[..., None]; both = np.median(C[good], 0); T = .5 * T + .5 * both
    low = blur(C, 5); fine = np.clip(C - low, -.02, .02); W = (W * (1 - keep))[..., None]; C = C * (1 - W) + (T + fine) * W
    if fid in CHIN:                                      # by place on the head, so that the face and the neck stay alike where they meet
        zc = z0 - .010; skin = M & (np.abs(x) < .09) & (z < zc + .02) & (z > z0 - .16) & (y < .05); w = step(zc + .004, zc - .012, z) * step(z0 - .135, z0 - .085, z) * skin; tone = both * (1 - .05 * step(zc - .02, zc - .07, z))[..., None]
        w = (w * (1 - keep))[..., None]; print("CHIN", fid, "texels", int((w > .5).sum())); C = C * (1 - w) + (tone + fine) * w
    C = surface.dilate(np.clip(C, 0, 1), M, 6); a[..., :3] = C; im.pixels.foreach_set(a.ravel()); im.update(); im.pack()
