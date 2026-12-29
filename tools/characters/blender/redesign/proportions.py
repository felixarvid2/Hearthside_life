"""Children and babies: bone lengths, pose and girth solved from points measured in the reference boards.

All numbers are board pixels: x from the figure's middle, y downwards (747 is the ground), d towards the viewer.
The rest pose is untouched; lengths become uniform bone scales, girth is given to the rest mesh.
"""
import math
import numpy as np
from mathutils import Matrix, Vector
from figures import F_MPP, M_MPP, GROUND

CHILD_LEG = [(-.1, 26.5, 27), (.0, 26.5, 27), (.30, 26.5, 25), (.58, 23.3, 20.5), (.87, 20.5, 19), (1.01, 20.4, 17), (1.12, 23.4, 14.5), (1.29, 25.4, 15), (1.47, 21.8, 12.8), (1.58, 18.7, 10.6), (1.70, 15.6, 9.4), (1.81, 13.3, 9.2), (1.95, 13.6, 11)]
CHILD_ARM = [(-.1, 16, 16), (0, 16.5, 16), (.25, 16, 15.5), (.5, 15.3, 15), (.8, 14.6, 14.2), (1.0, 14.6, 14.2), (1.25, 14.2, 13.8), (1.5, 12.2, 12), (1.75, 9.6, 9.6), (2.0, 8, 8)]
BABY_LEG = [(-.1, 19, 19), (0, 19.5, 19.5), (.5, 20, 20), (1.0, 21, 21), (1.35, 18, 18), (1.7, 13, 13), (2.0, 11, 11)]
BABY_ARM = [(-.1, 14, 14), (0, 14, 14), (.5, 13.6, 13.6), (.95, 12.6, 12.6), (1.3, 12.6, 12.6), (1.7, 10.4, 10.4), (2.0, 8.6, 8.6)]
TEEN_LEG = [(-.1, 36, 31), (0, 36, 31), (.13, 36, 30), (.345, 34, 28), (.5, 31, 25.5), (.7, 26.8, 23.7), (.85, 22.4, 21.6), (.99, 21.5, 19.5), (1.11, 23.5, 16), (1.24, 26, 18), (1.38, 26.7, 19.3), (1.55, 21, 15.5), (1.71, 16.5, 12.5), (1.87, 12.8, 10.7), (1.99, 13.5, 13)]
SPEC = {
 "F_teen": dict(hip=(31, 412), knee=(37, 551), ankle=(47, 716.7), shoulder=(49, 222), elbow=(97, 309), wrist=(156, 390), tip=(190, 447), chin=181, foot=.92, footw=1.08, toe=12, roll=(15, 36),
    torso=[(262, 50), (275, 49), (290, 47), (305, 45), (320, 44.5), (335, 48), (350, 53.5), (365, 58), (385, 62), (405, 65.5), (425, 67.5)], deep=.68, neck=[(175, 20.5), (190, 20.5), (196, 23)], leg=TEEN_LEG, round=(.35, .5),
    arm=[(-.1, 16, 16), (0, 16.5, 16), (.4, 15.5, 15.5), (.7, 15, 15), (1, 13.5, 13.5), (1.3, 15, 14.5), (1.5, 14, 13.5), (1.75, 10.5, 10.5), (2, 8, 8)]),
 "M_teen": dict(hip=(31, 412), knee=(39, 551), ankle=(48.5, 711.8), shoulder=(54, 217), elbow=(98, 305), wrist=(157, 387), tip=(191, 448), chin=173, foot=.90, footw=1.08, toe=12, roll=(15, 36),
    torso=[(258, 53), (285, 51.5), (300, 49.5), (315, 48.5), (330, 50), (350, 54.5), (370, 58.5), (390, 62), (410, 65.5), (430, 68)], deep=.70, neck=[(165, 22), (180, 22), (188, 26)], leg=TEEN_LEG, round=(.35, .5),
    arm=[(-.1, 19, 18), (0, 19.5, 18), (.4, 17, 17), (.7, 16, 16), (1, 15, 15), (1.3, 17, 16.5), (1.5, 15.5, 15), (1.75, 11.5, 11.5), (2, 8.5, 8.5)]),
 "F_child": dict(hip=(27.5, 470), knee=(28.5, 583), ankle=(36, 720.6), shoulder=(45, 321), elbow=(85, 383), wrist=(136, 444), tip=(171, 501), chin=289, foot=.80, footw=1.16, toe=7,
    torso=[(330, 42), (356, 41), (376, 40), (392, 39), (408, 38.5), (424, 42), (440, 46.5), (456, 49.5), (472, 52), (490, 53.5)], deep=.68, neck=[(284, 19), (300, 19.5), (306, 21)], leg=CHILD_LEG, arm=CHILD_ARM, round=(.35, .5)),
 "M_child": dict(hip=(27.5, 469), knee=(28.5, 582), ankle=(36, 715.7), shoulder=(46, 317.5), elbow=(85, 379.5), wrist=(136, 442), tip=(171, 500), chin=285.5, foot=.80, footw=1.16, toe=7,
    torso=[(330, 42), (356, 41.5), (376, 41), (392, 41), (408, 41), (424, 44), (440, 46.5), (456, 49), (472, 51), (490, 52.5)], deep=.70, neck=[(281, 19), (297, 19.5), (303, 21)], leg=CHILD_LEG, arm=CHILD_ARM, round=(.35, .5)),
 "F_baby": dict(seat=2.3, hip=(21, 723), knee=(64, 716, 20), ankle=(27, 731, 46), shoulder=(36, 631), elbow=(68, 650), wrist=(99, 667), tip=(131, 685), chin=616.5, foot=.46, footw=1.22, sole=True,
    torso=[(630, 34), (645, 37), (662, 36.5), (675, 36), (688, 37.5), (700, 39), (712, 37), (725, 32), (740, 24)], deep=.84, neck=[(608, 20), (616, 20.5), (622, 22)], leg=BABY_LEG, arm=BABY_ARM, round=(.8, .8)),
 "M_baby": dict(seat=1.75, hip=(21, 723), knee=(64, 716, 20), ankle=(27, 731, 46), shoulder=(36, 631), elbow=(68, 650), wrist=(98, 666.5), tip=(129, 684), chin=615.5, foot=.46, footw=1.22, sole=True,
    torso=[(630, 34), (645, 37), (662, 36.5), (675, 36), (688, 37.5), (700, 39), (712, 37), (725, 32), (740, 24)], deep=.84, neck=[(608, 20), (616, 20.5), (622, 22)], leg=BABY_LEG, arm=BABY_ARM, round=(.8, .8)),
}
unit = lambda v: v / max(np.linalg.norm(v), 1e-9)


def frame(d, f):
    """Right-handed frame with first axis d and second as close to f as possible."""
    d = unit(np.array(d, float)); f = np.array(f, float); f = unit(f - d * (f @ d)); return np.stack([d, f, np.cross(d, f)], 1)


def solve(fid, cfg, arm, menton, tip):
    """Scales and world rotations that put the joints where the board has them (side l; r is mirrored)."""
    q = SPEC[fid]; mpp = F_MPP if fid[0] == "F" else M_MPP; J = {b.name: np.array(b.head_local) for b in arm.data.bones}; e = cfg["e"]
    P = lambda k: np.array([q[k][0] * mpp, -(q[k][2] if len(q[k]) > 2 else 0) * mpp, (GROUND - q[k][1]) * mpp]); rot = {}
    hip, knee, ankle, sh, el, wr, tp = (P(k) for k in ("hip", "knee", "ankle", "shoulder", "elbow", "wrist", "tip"))
    e["pelvis"] = hip[0] / J["thigh_l"][0]; sp = hip[2] + (J["spine_01"][2] - J["thigh_l"][2]) * e["pelvis"]
    A = np.array([[J["clavicle_l"][2] - J["spine_01"][2], J["upperarm_l"][2] - J["clavicle_l"][2]], [J["clavicle_l"][0], J["upperarm_l"][0] - J["clavicle_l"][0]]]); s, c = np.linalg.solve(A, [sh[2] - sp, sh[0]])
    for k in ("spine_01", "spine_02", "spine_03"): e[k] = s
    nz = sp + (J["neck_01"][2] - J["spine_01"][2]) * s; hs = e["Head"]; e["neck_01"] = max(((GROUND - q["chin"]) * mpp - nz + (J["Head"][2] - menton) * hs) / (J["Head"][2] - J["neck_01"][2]), .12)
    L = lambda a, b: np.linalg.norm(J[b] - J[a])
    val = dict(clavicle=c, upperarm=np.linalg.norm(el - sh) / L("upperarm_l", "lowerarm_l"), lowerarm=np.linalg.norm(wr - el) / L("lowerarm_l", "hand_l"), hand=np.linalg.norm(tp - wr) / (tip - J["hand_l"][0]), thigh=np.linalg.norm(knee - hip) / L("thigh_l", "calf_l"), calf=np.linalg.norm(ankle - knee) / L("calf_l", "foot_l"), foot=q["foot"])
    d1, d2 = unit(knee - hip), unit(ankle - knee); fr = np.array([0, -1.0, 0])
    if q.get("sole"): k1, k2 = unit(-(d2 - d1 * (d1 @ d2))), unit(d1 - d2 * (d1 @ d2))
    else: k1 = k2 = fr
    def turn(a, b, d, f): r = frame(J[b] - J[a], fr); return frame(d, f) @ r.T
    c1, c2 = (math.radians(x) for x in q.get("roll", (15, 36))); down = lambda c: [0, -math.cos(c), -math.sin(c)]          # the thumb side turns down, the back of the hand towards the viewer
    Rl = dict(upperarm=frame(el - sh, fr) @ frame(J["lowerarm_l"] - J["upperarm_l"], fr).T, lowerarm=frame(wr - el, down(c1)) @ frame(J["hand_l"] - J["lowerarm_l"], fr).T, hand=frame(tp - wr, down(c2)) @ frame([1, 0, 0], fr).T, thigh=turn("thigh_l", "calf_l", d1, k1), calf=turn("calf_l", "foot_l", d2, k2))
    if q.get("sole"): Rl["foot"] = frame([.93, -.22, -.12], [.18, -.97, .10]) @ frame([0, -1, 0], [0, 0, -1]).T       # toes outwards, the sole towards the viewer
    else: a = math.radians(q["toe"]); Rl["foot"] = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    Rl["thumb_01"] = Rl["hand"] @ np.array(Matrix.Rotation(math.radians(14), 3, "Z") @ Matrix.Rotation(math.radians(-q.get("thumb", 40)), 3, "Y"))          # the thumb lies along the hand instead of under it
    m = np.diag([-1.0, 1, 1])
    for k, v in val.items(): e[k + "_l"] = e[k + "_r"] = float(v)
    for k, v in Rl.items(): rot[k + "_l"] = v; rot[k + "_r"] = m @ v @ m
    cfg["rot"] = rot; cfg["mpp"] = mpp; cfg["spec"] = q; cfg["zp"] = (sp, nz, hip[2]); cfg["low"] = hip[2] - (J["pelvis"][2] + (J["thigh_l"][2] - J["pelvis"][2]) * e["pelvis"])
    print("FIG SOLVE", fid, {k: round(float(v), 3) for k, v in e.items() if not k.endswith("_r")})


def pose(arm, cfg, view):
    e, R, Pz = {}, {}, {}
    for b in arm.data.bones:                               # parents come first
        p = b.parent.name if b.parent else None; pe = e.get(p, 1.0); e[b.name] = cfg["e"].get(b.name, pe); R[b.name] = cfg["rot"].get(b.name, R.get(p, np.eye(3)) if p and not p.startswith(("clavicle", "pelvis", "spine")) else np.eye(3)); h = np.array(b.head_local)
        Pz[b.name] = Pz[p] + R[p] @ (h - np.array(b.parent.head_local)) * pe if p else h
        pb = arm.pose.bones[b.name]; pb.matrix = Matrix.Translation(Vector(Pz[b.name])) @ Matrix([list(r) for r in R[b.name]]).to_4x4() @ b.matrix_local.to_3x3().to_4x4() @ Matrix.Scale(e[b.name], 4); view.update()
    return e


def lbs(co, W, cfg, arm):
    """Posed positions of rest points and the scale each point really gets from its mix of bones."""
    e, R, Pz = {}, {}, {}; out = np.zeros_like(co); es = np.zeros(len(co)); tot = np.zeros(len(co))
    for b in arm.data.bones:
        p = b.parent.name if b.parent else None; e[b.name] = cfg["e"].get(b.name, e.get(p, 1.0)); R[b.name] = cfg["rot"].get(b.name, R.get(p, np.eye(3)) if p and not p.startswith(("clavicle", "pelvis", "spine")) else np.eye(3)); h = np.array(b.head_local); Pz[b.name] = Pz[p] + R[p] @ (h - np.array(b.parent.head_local)) * e[p] if p else h
        w = W.get(b.name)
        if w is not None and w.any(): out += ((co - h) @ R[b.name].T * e[b.name] + Pz[b.name]) * w[:, None]; es += w * e[b.name]; tot += w
    tot = np.maximum(tot, 1e-6); out = out / tot[:, None]; out[:, 2] += cfg["zp"][2] - Pz["thigh_l"][2]; return out, np.maximum(es / tot, .05)          # heights counted from the ground of the board


def seams(co, W, cfg, arm, adj, skin, keep, relax, passes=30, extra=0):
    """Evens out the surface where bones of different scale meet. Done on the posed figure and carried back to the rest pose."""
    e, R = {}, {}; n = len(co); A = np.zeros((n, 3, 3)); S = np.zeros(n); post, es = lbs(co, W, cfg, arm); tot = np.zeros(n)
    for b in arm.data.bones:
        p = b.parent.name if b.parent else None; e[b.name] = cfg["e"].get(b.name, e.get(p, 1.0)); R[b.name] = cfg["rot"].get(b.name, R.get(p, np.eye(3)) if p and not p.startswith(("clavicle", "pelvis", "spine")) else np.eye(3)); w = W.get(b.name)
        if w is not None and w.any(): A += w[:, None, None] * R[b.name] * e[b.name]; S += w * np.abs(e[b.name] - es) / es; tot += w
    A /= np.maximum(tot, 1e-6)[:, None, None]; rate = np.maximum(np.clip((S - .015) / .08, 0, 1), extra) * skin * keep; weld, a, b, m = adj; r = np.zeros(m); np.maximum.at(r, weld, rate)
    for _ in range(4): q = r.copy(); np.maximum.at(q, a, r[b] * .82); r = q
    rate = r[weld] * skin * keep; d = relax(post, adj, rate, passes) - post; l = np.linalg.norm(d, axis=1); d *= (np.minimum(l, .03) / np.maximum(l, 1e-9))[:, None]; out = co + np.einsum("nij,nj->ni", back_to_rest(A, es, .12), d); far = out - co; l = np.linalg.norm(far, axis=1); return co + far * (np.minimum(l, .05) / np.maximum(l, 1e-9))[:, None]


def back_to_rest(A, es, soft=.22):
    """Inverse of the skinning per vertex, damped where opposing bones nearly cancel out."""
    T = np.transpose(A, (0, 2, 1)); return np.linalg.solve(T @ A + ((soft * es) ** 2)[:, None, None] * np.eye(3), T)


def plain_front(co, base, W, cfg, arm, adj, skin, relax, smooth):
    """Children and teenagers: from belly to thigh the side view is one straight, even line, front and back."""
    import likeness as LK
    A = LK.skin_matrix(W, cfg, arm); z = base[:, 2]; body = skin & (z < 1.20) & (z > .60) & (np.abs(base[:, 0]) < .27); s = np.array([1, 2, 3, 2, 1]) / 9; sm = lambda v: np.convolve(np.pad(v, 2, mode="edge"), s, "valid"); ends = None
    for turn in range(4):
        post, es = lbs(co, W, cfg, arm); q = post[:, 2]
        if turn == 0: za, zb = (np.median(q[body & (np.abs(z - h) < .015)]) for h in (.70, 1.12)); c = np.linspace(za - .02, zb + .02, 56); w = c[1] - c[0]
        lo, hi = np.array([(lambda y: (y.min(), y.max()) if len(y) > 3 else (np.nan, np.nan))(post[body & (np.abs(q - h) < w * 2.2), 1]) for h in c]).T; ok = ~np.isnan(lo); lo, hi = sm(sm(np.interp(c, c[ok], lo[ok]))), sm(sm(np.interp(c, c[ok], hi[ok])))
        if ends is None: ends = [(sm(v)[2], sm(v)[-3]) for v in (lo, hi)]
        t = np.clip((c - za) / (zb - za), 0, 1); t = t * t * (3 - 2 * t) * .5 + t * .5; F, B = (e0 + (e1 - e0) * t for e0, e1 in ends); l, h, f, b = (np.interp(q, c, v) for v in (lo, hi, F, B)); y = f + (post[:, 1] - l) / np.maximum(h - l, .02) * (b - f)
        m = body * smooth(za - .02, za + .03, q) * smooth(zb + .02, zb - .03, q); d = np.zeros_like(post); d[:, 1] = np.clip((y if turn < 2 else np.clip(post[:, 1], f, b)) - post[:, 1], -.06, .06) * m; d[:, 1] += (turn == 2) * .007 * smooth(.10, .05, np.abs(base[:, 0])) * smooth(.80, .86, z) * smooth(1.02, .94, z) * (post[:, 1] < (l + h) / 2) * body; co = co + np.einsum("nij,nj->ni", back_to_rest(A, es, .05), d)
        co = seams(co, W, cfg, arm, adj, skin, m, relax, (40, 24, 12, 8)[turn], m)
    return co


def bins(s, v, lo, hi, n=36, top=True):
    """Outline of scattered values along s, smoothed, holes filled."""
    c = np.linspace(lo, hi, n); w = (hi - lo) / n; o = np.full(n, np.nan)
    for i, x in enumerate(c):
        m = np.abs(s - x) < w * 1.1
        if m.any(): o[i] = (v[m].max() if top else v[m].min())
    g = ~np.isnan(o); o = np.interp(c, c[g], o[g]); o = np.convolve(np.pad(o, 1, mode="edge"), [.25, .5, .25], "valid"); return c, o


def round_ears(co, base, mask, H):
    """The ear's outline in the front view becomes the board's: a leaning oval, broad at the top, narrow at the lobe."""
    f = H.f; u = H.u; to, tt, tb = f["ear"]; wide = f["half"][0]; out = co.copy(); a = (to - wide * .90) / 2 * u; b = (tb - tt) / 2 * u; cx = (to + wide * .90) / 2 * u; cz = H.Z((tt + tb) / 2)
    for sx in (1, -1):
        i = np.nonzero((mask > .02) & (base[:, 0] * sx > 0))[0]; x = co[i, 0] * sx - cx; z = co[i, 2] - cz; x = x - z * .22; th = np.arctan2(z / b, x / a); r = np.hypot(x / a, z / b); c = np.linspace(-math.pi, math.pi, 41); top = np.array([r[np.abs((th - t + math.pi) % (2 * math.pi) - math.pi) < .16].max(initial=0) for t in c]); g = top > 0; top = np.interp(c, c[g], top[g])
        k = 1 / np.maximum(np.interp(th, c, top), .2); side = np.clip((np.cos(th) + .55) / .5, 0, 1); k = 1 + (np.clip(k, .4, 2.2) - 1) * side * mask[i]; nx = x * k; nz = z * k; nx = nx * (1 + .16 * np.clip(nz / b, -1, 1) * (nx > 0)); out[i, 0] = (nx + nz * .22 + cx) * sx; out[i, 2] = nz + cz
    return out


def slim_neck(co, base, W, cfg, arm, skin, menton):
    """Behind the jaw nothing is wider than the neck on the board; above the chin the limit opens towards the skull."""
    q = cfg["spec"]; mpp = cfg["mpp"]; post, es = lbs(co, W, cfg, arm); row = GROUND - post[:, 2] / mpp; T = np.array(q["neck"]).T; lim = (np.interp(row, T[0], T[1]) + np.maximum(q["chin"] - row, 0) * 1.1 + np.maximum(row - T[0][-1], 0) * 3) * mpp
    x = np.abs(post[:, 0]); st = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1)); near = np.clip(W["neck_01"] + W["Head"], 0, 1) * skin * st(-.03, .02, base[:, 1]) * st(menton + .05, menton + .02, base[:, 2]); soft = lim * .9 + lim * .1 * np.tanh(np.maximum(x - lim * .9, 0) / (lim * .1)); new = np.where(x > lim * .9, soft, x)
    out = co.copy(); out[:, 0] += np.sign(co[:, 0]) * (new - x) / es * near; return out


class Fit:
    """Measured on the skin once, then the same change is given to skin and cloth."""
    def __init__(self, co, W, cfg, arm, skin):
        self.cfg = cfg; self.arm = arm; q = self.q = cfg["spec"]; self.J = {b.name: np.array(b.head_local) for b in arm.data.bones}; J = self.J; self.zero = lambda W, n: np.zeros(n); self.data = {}
        co = co[skin]; W = {k: v[skin] for k, v in W.items()}
        for chain in ("leg", "arm"):
            s, p1, p2, w, mir = self.local(chain, co, W); ok = w > .5; lo, hi = -.12, 2.05; d = {}
            for k, v, top in (("hi", p1, True), ("lo", p1, False), ("bh", p2, True), ("bl", p2, False)): d[k] = bins(s[ok], v[ok], lo, hi, top=top)
            self.data[chain] = d
        t, arms, legs = self.torso_w(W, len(co)); ok = (t > .55) & (arms < .06); zz = co[ok, 2]; lo, hi = J["pelvis"][2] - .10, J["upperarm_l"][2] - .02
        self.data["torso"] = dict(x=bins(zz, np.abs(co[ok, 0]), lo, hi), f=bins(zz, co[ok, 1], lo, hi, top=False), b=bins(zz, co[ok, 1], lo, hi))
        ok = (W["neck_01"] > .5) & (np.abs(co[:, 0]) < .1); zz = co[ok, 2]; self.data["neck"] = dict(x=bins(zz, np.abs(co[ok, 0]), zz.min(), zz.max(), 14), f=bins(zz, co[ok, 1], zz.min(), zz.max(), 14, top=False), b=bins(zz, co[ok, 1], zz.min(), zz.max(), 14))

    def torso_w(self, W, n):
        g = lambda *k: sum((W.get(x, np.zeros(n)) for x in k), np.zeros(n)); sd = lambda *k: g(*[x + s for x in k for s in ("_l", "_r")])
        return g("pelvis", "spine_01", "spine_02", "spine_03"), sd("upperarm", "lowerarm", "hand", "clavicle"), sd("thigh", "calf")

    def local(self, chain, co, W):
        """Position along the limb (0..1 first bone, 1..2 second), offset in the front view and in depth."""
        J = self.J; n = len(co); a, b, c = [J[k + "_l"] for k in (("thigh", "calf", "foot") if chain == "leg" else ("upperarm", "lowerarm", "hand"))]; m = np.sign(co[:, 0]) + (co[:, 0] == 0); p = co * np.stack([m, np.ones(n), np.ones(n)], 1); i, f = (2, 0) if chain == "leg" else (0, 2)
        s1 = (p[:, i] - a[i]) / (b[i] - a[i]); s2 = 1 + (p[:, i] - b[i]) / (c[i] - b[i]); s = np.where(s1 < 1, s1, s2); ax = np.stack([np.interp(s, [0, 1, 2], [a[k], b[k], c[k]]) for k in range(3)], 1)
        z = np.zeros(n); w = sum(np.where(m > 0, W.get(k + "_l", z), W.get(k + "_r", z)) for k in (("thigh", "calf") if chain == "leg" else ("upperarm", "lowerarm")))
        return s, p[:, f] - ax[:, f], p[:, 1] - ax[:, 1], w, (m, f, ax)

    def limb(self, chain, co, W, cloth=False):
        q = self.q; mpp = self.cfg["mpp"]; e = self.cfg["e"]; s, p1, p2, w, (m, f, ax) = self.local(chain, co, W); d = self.data[chain]; k0, k1 = ("thigh_l", "calf_l") if chain == "leg" else ("upperarm_l", "lowerarm_l"); T = np.array(q[chain]).T; es = lbs(co, W, self.cfg, self.arm)[1]
        out, inn = np.interp(s, T[0], T[1]) * mpp / es, np.interp(s, T[0], T[2]) * mpp / es; at = lambda k: np.interp(s, *d[k]); hi, lo, bh, bl = at("hi"), at("lo"), at("bh"), at("bl")
        h = np.maximum((hi - lo) / 2, 1e-4); u = (p1 - (hi + lo) / 2) / h; D = np.maximum((bh - bl) / 2, 1e-4); v = (p2 - (bh + bl) / 2) / D; r = np.maximum(np.hypot(u, v), .05); k = np.clip(r, .45, 1.6) ** (-q["round"][0 if chain == "leg" else 1]); H = (out + inn) / 2
        if cloth: k = 1.0; uc, vc = np.clip(u, -1, 1), np.clip(v, -1, 1)           # cloth follows the skin under it and keeps its own fall outside
        else: uc, vc = u, v
        n1 = (out - inn) / 2 + uc * k * H + (u - uc) * h; n2 = (bh + bl) / 2 * (.3 if q.get("sole") else .8) + vc * k * H * 1.04 + (v - vc) * D
        a = np.clip((w - .05) / .9, 0, 1) if chain == "arm" else np.clip((w - .15) / .6, 0, 1); a = a * a * (3 - 2 * a); a *= 1 - np.clip((s - 1.86) / .16, 0, 1); a *= np.clip((s + .25) / .25, 0, 1)
        r = co.copy(); r[:, f] += (n1 - p1) * a * (m if f == 0 else 1); r[:, 1] += (n2 - p2) * a; return r

    def __call__(self, co, W, cloth=False):
        n = len(co); q = self.q; mpp = self.cfg["mpp"]; e = self.cfg["e"]; J = self.J; sp, nz, hz = self.cfg["zp"]; t, arms, legs = self.torso_w(W, n); out = co.copy()
        post, es = lbs(co, W, self.cfg, self.arm); row = GROUND - post[:, 2] / mpp; z = co[:, 2]; T = np.array(q["torso"]).T; d = self.data["torso"]; zt = J["upperarm_l"][2] - .10; zc = np.minimum(z, zt)
        have, fr, bk = (np.maximum(np.interp(zc, *d["x"]), 1e-3), np.interp(zc, *d["f"]), np.interp(zc, *d["b"])); top = np.interp(zt, np.sort(z[t > .5]), np.sort(row[t > .5])[::-1]) if (t > .5).any() else 0; want = np.interp(np.maximum(row, top), T[0], T[1]) * mpp
        cl = W.get("clavicle_l", np.zeros(n)) + W.get("clavicle_r", np.zeros(n)); wn = W.get("neck_01", np.zeros(n)); a = np.clip(t + cl, 0, 1); kx = want / have / es; ky = want * q["deep"] / np.maximum((bk - fr) / 2, 1e-3) / es
        d = self.data["neck"]; T = np.array(q["neck"]).T; H = np.interp(row, T[0], T[1]) * mpp; nx = H / np.maximum(np.interp(z, *d["x"]), 1e-3) / es; ny = H * .95 / np.maximum((np.interp(z, *d["b"]) - np.interp(z, *d["f"])) / 2, 1e-3) / es; nm = (np.interp(z, *d["f"]) + np.interp(z, *d["b"])) / 2; mid = (fr + bk) / 2
        if cloth:                                         # beyond the skin only the skin's own change is added
            kx = 1 + (kx - 1) * np.minimum(1, have / np.maximum(np.abs(co[:, 0]), 1e-4)); ky = 1 + (ky - 1) * np.minimum(1, np.maximum((bk - fr) / 2, 1e-3) / np.maximum(np.abs(co[:, 1] - mid), 1e-4))
        out[:, 0] += co[:, 0] * ((kx - 1) * a + (np.clip(nx, .3, 3) - 1) * wn); out[:, 1] += (co[:, 1] - mid) * (ky - 1) * a + (co[:, 1] - nm) * (np.clip(ny, .3, 3) - 1) * wn
        for c in ("leg", "arm"): out = self.limb(c, out, W, cloth) if c == "arm" else self._leg(co, out, W, cloth)
        if "seat" in q: hz0 = J["thigh_l"][2]; out[:, 2] += np.minimum(co[:, 2] - hz0, 0) * (q["seat"] - 1) * W.get("pelvis", np.zeros(n))
        g = W.get("foot_l", np.zeros(n)) + W.get("foot_r", np.zeros(n)) + W.get("ball_l", np.zeros(n)) + W.get("ball_r", np.zeros(n)); cx = J["foot_l"][0] * np.sign(co[:, 0]); out[:, 0] += (co[:, 0] - cx) * (q["footw"] - 1) * g
        return out

    def _leg(self, co, out, W, cloth=False):
        d = self.limb("leg", co, W, cloth) - co; s, _, _, w, _ = self.local("leg", co, W); a = np.clip((w - .15) / .6, 0, 1); a = a * a * (3 - 2 * a); a *= np.clip((s + .25) / .25, 0, 1); a = np.minimum(a, 1); return co + d + (out - co) * (1 - a)[:, None]
