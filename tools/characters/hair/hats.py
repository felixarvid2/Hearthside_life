"""Builds the hats for both bodies: python3 tools/characters/hair/hats.py [ids...]   (needs numpy and scipy)

A hat is a set of rings around the scalp of head.py, so it fits either head; ribs, seams and ribbons are vertex colours that
shade the chosen colour. Hair under it is pressed down by the hairstyle's own `hat` key (build.py), which reaches full
strength 2.5 cm above the eyes: keep edges above that at the front. Writes accessories/<id>__<body>.glb and the manifest entry.
"""
import json
import sys

import numpy as np

from build import PUB, keys, rig, skeleton
from glb import Writer
from head import EYE, Head, smoothstep, unit

N = 96
AZ = np.arange(N) * 360 / N  # 0 = the face, 90 = the figure's left ear
A = np.radians(AZ)
FRONT = (np.cos(A) + 1) / 2  # 1 at the face, 0 at the back


class Hat:
    def __init__(self, head):
        self.h = head; self.parts = {}

    def shell(self, edge, t, gap):
        """A ring of the crown: t 0 at the edge (heights per azimuth, above the eyes), 1 at the top; gap in metres off the scalp."""
        h = self.h; y = h.eye + edge - h.C[1]; el = np.full(N, 20.0)
        for _ in range(12):  # the elevation at which the scalp is at the edge's height
            d = np.stack([np.sin(A) * np.cos(np.radians(el)), np.sin(np.radians(el)), np.cos(A) * np.cos(np.radians(el))], -1)
            el = np.degrees(np.arcsin(np.clip(y / (h.radius(d) + 0.010), -0.9, 0.95)))
        e = np.radians(el + (89.9 - el) * t); d = np.stack([np.sin(A) * np.cos(e), np.sin(e), np.cos(A) * np.cos(e)], -1)
        return h.C + d * (h.radius(d) + gap)[:, None]

    def rings(self, rows, shade=None, part="main", closed=True):
        """Sews rows of points into a surface. shade: per row a number or one per point."""
        P = np.stack(rows); R, C = P.shape[:2]; k = np.arange(C if closed else C - 1); q = (k + 1) % C
        c = np.ones((R, C)) if shade is None else np.stack([np.broadcast_to(s, C) for s in shade])
        f = []
        for r in range(R - 1):
            a, b, d, e = r * C + k, r * C + q, (r + 1) * C + q, (r + 1) * C + k
            f += [np.stack([a, b, d], 1), np.stack([a, d, e], 1)]
        f = np.concatenate(f); p = P.reshape(-1, 3); n = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
        f = f[np.linalg.norm(n, axis=1) > 1e-12]; n = n[np.linalg.norm(n, axis=1) > 1e-12]
        vn = np.zeros_like(p)
        for i in range(3):
            np.add.at(vn, f[:, i], n)
        self.parts.setdefault(part, []).append((p, unit(vn), c.reshape(-1), f))

    def ball(self, at, r, flat=1.0, part="main", shade=1.0):
        e = np.radians(np.linspace(-90, 90, 9)); u = np.radians(np.arange(16) * 22.5)
        self.rings([at + r * np.stack([np.sin(u) * np.cos(x), np.full(16, np.sin(x) * flat), np.cos(u) * np.cos(x)], 1) for x in e], [shade] * 9, part)

    def done(self):
        out = {}
        for k, v in self.parts.items():
            at = np.cumsum([0] + [len(x[0]) for x in v])
            out[k] = tuple(np.concatenate([x[i] for x in v]) for i in range(3)) + (np.concatenate([x[3] + o for x, o in zip(v, at)]),)
        return out


def outward(rows):
    return unit(np.stack([np.sin(A), 0 * A, np.cos(A)], 1))


def brim(hat, base, width, drop, part="main", shade=None, thick=0.0028, steps=9):
    """A brim all the way round from the ring `base`: `width` per azimuth, drop(t) the height over its width."""
    out = outward(None); top, low, c = [], [], []
    for t in np.linspace(0, 1, steps):
        p = base + out * (width * t)[:, None]; p[:, 1] += drop(t); top.append(p)
        c.append(np.ones(N) if shade is None else shade(t))
        low.append(p - np.array([0, thick, 0]))
    edge = (top[-1] + low[-1]) / 2 + out * thick * 0.6
    hat.rings(low[:1] * 1 + top + [edge] + low[::-1], c[:1] + c + [c[-1]] + [x * 0.8 for x in c[::-1]], part)


def beanie(h):
    edge = 0.020 + 0.032 * FRONT
    # ribs are finer than the rings: shade them and move every other point
    r = np.where(np.arange(N) % 3 == 0, 0.0, 1.0); shade = 0.72 + 0.28 * r
    rows, c = [], []
    for t, g in [(0.30, .010), (0.02, .010), (0, .013), (-0.01, .017), (0.03, .0215), (0.12, .0225), (0.24, .022), (0.31, .019), (0.335, .013)]:
        rows.append(h.shell(edge, t, g + 0.0014 * r)); c.append(shade * (0.8 if g < .012 else 1))
    h.rings(rows, c)
    rows, c = [], []
    for t in np.linspace(0.30, 1, 16):
        pleat = smoothstep(0.72, 0.97, t) * (np.cos(np.radians(AZ * 8)) * 0.5 - 0.5)
        rows.append(h.shell(edge, t, 0.012 + 0.012 * smoothstep(0.3, 0.9, t) + 0.0012 * r * (1 - t) + 0.004 * pleat)); c.append((0.8 + 0.2 * r) * (1 + 0.25 * pleat))
    h.rings(rows, c)


def cap_baseball(h):
    edge = 0.024 + 0.030 * FRONT; k = np.abs((AZ % 60) - 30)  # degrees to the nearest of six seams
    seam = np.where(k < 2, 0.62, 1.0)
    rows, c = [], []
    for t in [0.10, 0.0, 0.0, 0.03, 0.08, *np.linspace(0.16, 1, 14)]:
        tall = 0.010 * smoothstep(0.45, 0.95, FRONT) * smoothstep(0.0, 0.45, t) * (1 - smoothstep(0.75, 1.0, t))
        g = 0.007 if len(rows) < 2 else 0.0105 + tall + 0.004 * smoothstep(0.3, 1, t) - 0.0012 * (k < 2)
        rows.append(h.shell(edge, t, g)); c.append(seam * (0.7 if len(rows) < 3 else 1) * (0.8 if abs(t - 0.08) < .001 else 1))
    h.rings(rows, c)
    h.ball(rows[-1].mean(0) + [0, 0.001, 0], 0.0075, 0.55)
    # the visor
    M = 41; az = np.linspace(-60, 60, M); base = h.shell(edge, 0, 0.0105); base = np.stack([np.interp(az % 360, np.append(AZ, 360), np.append(base[:, i], base[0, i])) for i in range(3)], 1)
    length = 0.078 * np.sqrt(np.clip(1 - np.abs(az / 61) ** 3.2, 0, 1)); top, low, c = [], [], []
    for t in np.linspace(0, 1, 10):
        p = base + np.stack([base[:, 0] * 0.06 * t, -0.10 * length * t - t * 2.6 * base[:, 0] ** 2 + 0.004 * np.sin(np.pi * t), length * t], 1)
        top.append(p + [0, 0.0018, 0]); low.append(p - [0, 0.0018, 0]); c.append(np.full(M, 0.8 if int(round(t * 9)) in (3, 5, 7) else 1.0))
    rim = (top[-1] + low[-1]) / 2 + [0, 0, 0.0015]
    h.rings(top + [rim] + low[::-1], c + [c[-1]] + [x * 0.75 for x in c[::-1]], "detail", closed=False)


def bucket_hat(h):
    edge = 0.026 + 0.030 * FRONT; rows, c = [], []
    for t in [0.10, *np.linspace(0, 0.62, 9), 0.66, 0.70, *np.linspace(0.76, 1, 5)]:
        side = 0.013 + 0.010 * smoothstep(0.1, 0.62, t); g = side - 0.006 * smoothstep(0.66, 1.0, t)
        rows.append(h.shell(edge, t, 0.009 if not rows else g)); c.append(0.68 if abs(t - 0.66) < .001 or len(rows) == 2 else 1.0)
    h.rings(rows, c)
    brim(h, h.shell(edge, 0, 0.012), 0.050 + 0.004 * FRONT, lambda t: -0.034 * t ** 1.15, shade=lambda t: np.full(N, 0.82 if int(round(t * 9)) % 2 else 1.0), steps=10)


def fedora(h):
    edge = 0.030 + 0.030 * FRONT; rows, c = [], []; ts = np.linspace(0, 1, 18)
    for t in [0.1, *ts]:
        p = h.shell(edge, t, 0.009 if not rows else 0.0115 + 0.028 * smoothstep(0.25, 0.8, t))
        if rows:
            dent = np.exp(-(p[:, 0] / 0.022) ** 2) * smoothstep(0.55, 0.9, t) * 0.022  # the crease on top
            pinch = smoothstep(0.35, 0.65, t) * (1 - smoothstep(0.8, 1.0, t)) * np.exp(-((np.abs((AZ + 180) % 360 - 180) - 38) / 20) ** 2) * 0.013
            p[:, 1] -= dent; p[:, 0] -= np.sin(A) * pinch; p[:, 2] -= np.cos(A) * pinch * 0.5
        rows.append(p); c.append(0.7 if len(rows) == 1 else 1.0)
    h.rings(rows, c)
    # sides up, front down
    wave = np.sin(A) ** 2 * 0.013 - np.where(np.cos(A) > 0, np.cos(A) ** 3, 0) * 0.010
    brim(h, h.shell(edge, 0, 0.011), 0.054 + 0.006 * FRONT, lambda t: wave * t ** 2 - 0.004 * t, shade=lambda t: np.full(N, 0.78 if t > 0.94 else 1.0))
    band, c = [], []
    for t, g in [(0.0, .0115), (0.005, .0145), (0.03, .0155), (0.16, .0165), (0.205, .0165), (0.215, .0125)]:
        band.append(h.shell(edge, t, g)); c.append(1.0)
    h.rings(band, c, "detail")
    # a flat bow at the figure's left
    k = np.arange(20, 28); lo, hi = h.shell(edge, 0.03, 0.021), h.shell(edge, 0.18, 0.022); r = [lo[k], (lo[k] * 0.5 + hi[k] * 0.5) + outward(None)[k] * 0.002, hi[k]]
    h.rings(r, [0.8, 1, 0.8], "detail", closed=False)


def sun_hat(h):
    edge = 0.030 + 0.032 * FRONT; rows, c = [], []
    ts = [0.1, *np.linspace(0, 1, 24)]
    for i, t in enumerate(ts):
        rows.append(h.shell(edge, t, 0.009 if not i else 0.012 + 0.012 * smoothstep(0.1, 0.7, t)))
        c.append((0.46 if 0.0 < t < 0.2 else 0.84 if i % 2 else 1.0) if i else 0.7)
    h.rings(rows, c)
    wave = 0.007 * np.sin(A * 3 + 0.6) + 0.004 * np.sin(A * 5)
    brim(h, h.shell(edge, 0, 0.0115), 0.098 - 0.010 * np.cos(A), lambda t: (-0.024 + 0.012 * np.cos(A)) * t ** 1.4 + wave * t ** 2, shade=lambda t: np.full(N, 0.84 if int(round(t * 16)) % 2 else 1.0), steps=17)


def beret(h):
    edge = 0.032 + 0.028 * FRONT; rows, c = [], []
    for t, g in [(0.12, .008), (0.0, .008), (0, .011), (0.05, .0125), (0.09, .012)]:
        rows.append(h.shell(edge, t, g)); c.append(0.8)
    b = rows[-1]; mid = b.mean(0); lean = np.array([-0.020, 0, -0.010]); out = b - mid; out[:, 1] = 0
    fold = 1 + 0.012 * np.sin(A * 7 + 1) + 0.010 * np.sin(A * 4)
    # out over the band, round, and back in over the head
    for a in np.linspace(-70, 90, 15):
        s = np.cos(np.radians(a)); up = np.sin(np.radians(a)); r = np.where(a < 0, 1.02 + 0.24 * s, 1.26 * s)
        top = h.h.top + 0.026; y0 = mid[1] + 0.022; y = y0 + (0.018 * up if a < 0 else (top - y0) * up ** 0.9)
        k = smoothstep(-70, 10, a); p = mid + out * (r * (1 + (fold - 1) * s))[:, None] + lean * k
        p[:, 1] = b[:, 1] * (1 - k) + (y + 0.10 * (p[:, 0] - mid[0]) * k) * k + 0.002 * (1 - k)
        rows.append(p); c.append(1.0)
    h.rings(rows, c)
    tip = rows[-1].mean(0); u = np.radians(np.arange(8) * 45); h.rings([tip + np.stack([np.sin(u) * r, np.full(8, y), np.cos(u) * r], 1) for y, r in ((-0.004, 0.0035), (0.012, 0.003), (0.013, 0.0001))])


HATS = {f.__name__: f for f in (beanie, cap_baseball, bucket_hat, fedora, sun_hat, beret)}


def build(hid, body, entry):
    head = Head(body); h = Hat(head); HATS[hid](h); parts = h.done(); g, sk, names, _ = rig(body); out, roots, skin = skeleton(g, sk)
    out.append({"name": f"Accessory_{hid}", "mesh": 0, "skin": 0}); mats = {r["id"]: r["materials"][0] for r in entry["colorRegions"]}
    doc = {"asset": {"version": "2.0", "generator": "Hearthside hat builder"}, "scene": 0, "scenes": [{"name": "Scene", "nodes": roots + [len(out) - 1]}], "nodes": out, "skins": [skin],
           "materials": [{"name": mats[k], "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": [0.8, 0.8, 0.8, 1], "metallicFactor": 0, "roughnessFactor": 0.85}} for k in parts]}
    w = Writer(doc); prims = []; tris = 0
    for i, (p, n, c, f) in enumerate(parts.values()):
        # the sheets are drawn from both sides: let the normals point away from the head
        flip = ((p - head.C) * n).sum(1) < 0
        if flip.mean() > 0.5:
            n = -n; f = f[:, ::-1]
        K = keys(head, p); J = np.zeros((len(p), 4), np.uint8); J[:, 0] = names.index("Head"); W = np.zeros((len(p), 4), np.float32); W[:, 0] = 1
        col = np.clip(np.stack([c ** 2.2] * 3 + [np.ones_like(c)], 1) * 65535, 0, 65535).round().astype(np.uint16)
        prims.append({"attributes": {"POSITION": w.add(p.astype(np.float32), "VEC3", 34962, True), "NORMAL": w.add(n.astype(np.float32), "VEC3", 34962), "COLOR_0": w.add(col, "VEC4", 34962, normalized=True),
                                     "JOINTS_0": w.add(J, "VEC4", 34962), "WEIGHTS_0": w.add(W, "VEC4", 34962)},
                      "indices": w.add(f.astype(np.uint16).reshape(-1, 1), "SCALAR", 34963), "material": i, "targets": [{"POSITION": w.add(K[k].astype(np.float32), "VEC3", 34962, True)} for k in ("young", "face2")]})
        tris += len(f)
    skin["inverseBindMatrices"] = w.add(g.read(sk["inverseBindMatrices"]).astype(np.float32), "MAT4")
    doc["meshes"] = [{"name": f"Accessory_{hid}", "primitives": prims, "weights": [0, 0], "extras": {"targetNames": ["young", "face2"]}}]
    w.save(f"{PUB}/{entry['files'][body]}")
    return tris


def main():
    ids = sys.argv[1:] or list(HATS); path = f"{PUB}/manifest.json"; man = json.load(open(path)); at = {g["id"]: g for g in man["garments"]}
    for hid in ids:
        e = at[hid]; e["source"] = "tools/characters/hair/hats.py"; e["followsMorphs"] = ["young", "face2"]
        e["license"] = "Hearthside original (modelled by tools/characters/hair on Quaternius CC0 bodies)"
        tris = max(build(hid, b, e) for b in EYE); print(hid, tris)
        if "stats" in e:
            e["stats"]["triangles"] = tris
    with open(path, "w") as f:
        json.dump(man, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
