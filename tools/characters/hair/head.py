"""The body a hairstyle grows on: its scalp as a radius per direction, its skin to collide with, its shape keys."""
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb import Glb  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../.."))
EYE = {"ubc_male": 1.700, "ubc_female": 1.658}


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def direction(az, el):
    """Azimuth 0 = the face, 90 = the figure's left ear, 180 = the back; elevation 90 = straight up. Degrees."""
    a, e = np.broadcast_arrays(np.radians(az), np.radians(el))
    return np.stack([np.sin(a) * np.cos(e), np.sin(e), np.cos(a) * np.cos(e)], -1)


class Head:
    def __init__(self, body):
        g = Glb(f"{ROOT}/public/assets/characters/modular/bodies/{body}.glb"); j = g.json
        P, N, F, K, at = [], [], [], {}, 0
        for m in j["meshes"]:
            names = m["extras"]["targetNames"]
            for p in m["primitives"]:
                if not j["materials"][p["material"]]["name"].startswith("M_Skin"):
                    continue
                pos = g.read(p["attributes"]["POSITION"]).astype(float)
                P.append(pos); N.append(g.read(p["attributes"]["NORMAL"]).astype(float))
                F.append(g.read(p["indices"]).astype(int).reshape(-1, 3) + at); at += len(pos)
                for k in ("young", "face2"):
                    K.setdefault(k, []).append(g.read(p["targets"][names.index(k)]["POSITION"]).astype(float))
        self.P, self.N, self.F = np.concatenate(P), np.concatenate(N), np.concatenate(F)
        self.keys = {k: np.concatenate(v) for k, v in K.items()}
        self.body = body; self.eye = EYE[body]
        top = self.P[:, 1].max(); head = self.P[self.P[:, 1] > self.eye]
        mid = np.abs(head[:, 0]) < 0.02
        self.C = np.array([0, self.eye + 0.028, (head[mid, 2].max() + head[mid, 2].min()) / 2 - 0.004])
        self.top = top
        self._scalp()
        # collision samples: the skin's vertices and the middles of its faces and edges
        A, B, D = (self.P[self.F[:, i]] for i in range(3)); a, b, d = (self.N[self.F[:, i]] for i in range(3))
        S = np.concatenate([self.P, (A + B + D) / 3, (A + B) / 2, (B + D) / 2, (A + D) / 2])
        n = unit(np.concatenate([self.N, a + b + d, a + b, b + d, a + d]))
        ear = (np.abs(S[:, 0]) > 0.070) & (np.abs(S[:, 1] - self.eye + 0.01) < 0.055) & (np.abs(S[:, 2] - self.C[2]) < 0.06)
        self.S, self.Sn = S[~ear], n[~ear]; self.tree = cKDTree(self.S)

    def _scalp(self):
        """Radius of the head per direction, without the ears, on a (elevation, azimuth) grid."""
        el = np.linspace(-90, 90, 91); az = np.linspace(-180, 180, 145)
        E, A = np.meshgrid(el, az, indexing="ij"); D = direction(A, E).reshape(-1, 3)
        near = np.nonzero((self.P[self.F][:, :, 1] > self.C[1] - 0.2).all(1))[0]
        T = self.P[self.F[near]] - self.C
        e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; best = np.zeros(len(D))
        for s in range(0, len(D), 512):
            d = D[s:s + 512]; h = np.cross(d[:, None], e2[None]); a = np.einsum("tj,dtj->dt", e1, h)
            f = np.where(np.abs(a) > 1e-12, 1 / np.where(np.abs(a) > 1e-12, a, 1), 0)
            u = f * np.einsum("tj,dtj->dt", -T[:, 0], h); q = np.cross(-T[:, 0], e1)
            v = f * np.einsum("dj,tj->dt", d, q); t = f * np.einsum("tj,tj->t", e2, q)[None]
            ok = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (t > 0)
            best[s:s + 512] = np.where(ok, t, 0).max(1)
        r = best.reshape(E.shape)
        # the ears: fill from the head around them
        x = np.abs(D[:, 0].reshape(E.shape) * r); y = D[:, 1].reshape(E.shape) * r
        a = np.abs(A); ear = (a > 62) & (a < 128) & (E < 22) & (E > -42)
        for i in range(len(el)):
            for lo, hi in ((62, 128), (-128, -62)):
                k = np.nonzero((az >= lo) & (az <= hi) & ear[i])[0]
                if len(k):
                    l, h = k[0] - 1, k[-1] + 1; t = (k - l) / (h - l)
                    # the flat side of a head: a straight line between front and back of the ear, bulging a little
                    p0, p1 = D.reshape(*E.shape, 3)[i, l] * r[i, l], D.reshape(*E.shape, 3)[i, h] * r[i, h]
                    n0 = np.array([p1[2] - p0[2], 0, p0[0] - p1[0]]); n0 = n0 / np.linalg.norm(n0) * np.sign(p0[0])
                    n0 = n0 if n0[0] * p0[0] > 0 else -n0
                    dd = D.reshape(*E.shape, 3)[i, k]; c = (p0 * n0).sum()
                    r[i, k] = c / np.maximum((dd * n0).sum(1), 0.2) + 0.004 * np.sin(np.pi * t)
        self.raw = best.reshape(E.shape)
        r = np.concatenate([r[:, -13:-1], r, r[:, 1:13]], 1); r = gaussian_filter(r, (1.0, 1.0), mode="nearest")[:, 12:-12]
        self.grid = r

    def radius(self, d):
        el = np.degrees(np.arcsin(np.clip(d[..., 1], -1, 1))); az = np.degrees(np.arctan2(d[..., 0], d[..., 2]))
        return map_coordinates(self.grid, [(el + 90) / 2, (az + 180) / 2.5], order=1, mode="nearest")

    def on(self, d, h=0.0):
        """The point above the scalp in a direction, `h` metres out."""
        return self.C + d * (self.radius(d) + h)[..., None]

    def outside(self, p, margin):
        """Pushes points that are inside the skin (or nearer than `margin`) out of it."""
        shape = p.shape; q = p.reshape(-1, 3); m = np.broadcast_to(margin, shape[:-1]).reshape(-1)
        dist, i = self.tree.query(q, k=6); w = 1 / (dist + 0.004) ** 2; w /= w.sum(1, keepdims=True)
        n = unit((self.Sn[i] * w[..., None]).sum(1)); s = (((q[:, None] - self.S[i]) * self.Sn[i]).sum(2) * w).sum(1)
        push = np.clip(m - s, 0, 0.08) * (dist[:, 0] < 0.12)
        return (q + n * push[:, None]).reshape(shape)


if __name__ == "__main__":
    for b in EYE:
        h = Head(b); print(b, "C", h.C, "top", h.top)
        for a in (0, 30, 50, 70, 90, 110, 130, 150, 180):
            print(a, [round(float(h.radius(direction(np.array([a]), e))[0]) * 1000) for e in (-50, -40, -30, -20, -10, 0, 10, 20, 30, 45, 60, 75, 90)], [round(float(x) * 1000) for x in h.raw[[25, 35, 45, 55]][:, int((a + 180) / 2.5)]])
        e = h.P[(np.abs(h.P[:, 0]) > 0.078) & (h.P[:, 1] > h.eye - 0.08)]; print("ear", e.min(0) - h.C, e.max(0) - h.C)
