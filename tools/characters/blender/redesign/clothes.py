"""Outlines of the presentation layers. Every piece is its own object; none of it is part of the body."""
import numpy as np
from geometry import smooth

BASE = {"ubc_female": dict(sh=1.418, sx=.152, crotch=.862, waist=1.15), "ubc_male": dict(sh=1.456, sx=.212, crotch=.875, waist=1.19)}


def neck_scoop(p, top, w, front, back, y0=.03):
    d = np.where(p[:, 1] < y0, front, back)
    r = ((np.abs(p[:, 0]) / w) ** 2.6 + (np.clip(top - p[:, 2], 0, None) / d) ** 2.6) ** (1 / 2.6)
    f = (r - 1) * np.minimum(w, d)
    return np.where(p[:, 2] > top, np.abs(p[:, 0]) - w, f)


def armhole(p, sx, sh, strap):
    ax = np.interp(p[:, 2], [sh - .17, sh - .115, sh - .07, sh, sh + .08], [sx + .10, sx + .012, sx - .012, strap, strap - .006])
    return ax - np.abs(p[:, 0])


def top_field(b, strap=.118, neck=(.078, .105, .055), hem=None, up=.05, sx=None):
    B = BASE[b]

    def f(p):
        v = np.minimum(np.minimum(neck_scoop(p, B["sh"] + up, *neck), armhole(p, sx or B["sx"], B["sh"], strap)), B["sh"] + .075 - p[:, 2])
        return v if hem is None else np.minimum(v, p[:, 2] - hem)
    return f


def brief_field(b, waist, front=.56, back=.30, drop=.0):
    B = BASE[b]

    def f(p):
        k = np.where(p[:, 1] < .03, front, back); x = np.abs(p[:, 0]); line = B["crotch"] - .012 - drop + np.clip(x - .035, 0, None) * k
        return np.minimum((p[:, 2] - line) * .85, waist - p[:, 2])
    return f


def leg_field(b, hem, waist=9.0):
    return lambda p: np.minimum(p[:, 2] - hem, waist - p[:, 2])


def both(*fs):
    return lambda p: np.min([f(p) for f in fs], axis=0)
