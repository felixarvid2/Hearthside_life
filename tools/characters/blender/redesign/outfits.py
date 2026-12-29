"""Ten new garments, one for each figure, after the wardrobe sheets (Hearthside-Wardrobe-100 and Hearthside-Vol2).
blender -b Hearthside-Characters.blend --python-use-system-env --python outfits.py -- --out X.blend [--only F_adult,M_baby] [--shots dir] [--res 1000]"""
import bpy, sys, os, math, types
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tailor as T
import underlag, ansikte, profil, bad
from tailor import Garment, Figure, smooth, unit, UP

a_ = sys.argv[sys.argv.index("--") + 1:]; A = {a_[i][2:]: a_[i + 1] for i in range(0, len(a_), 2)}
STAR = [(math.sin(i * math.pi / 5) * (1 if i % 2 == 0 else .45), math.cos(i * math.pi / 5) * (1 if i % 2 == 0 else .45)) for i in range(10)]
CREAM, GOLD, GREY, NAVY = (.93, .86, .75), (.84, .62, .23), (.62, .61, .60), (.175, .205, .34)
lerp = lambda *k: (lambda x: np.interp(x, [a for a, _ in k], [b for _, b in k]))


class Cut:
    """Field and openings shared by all patterns. Eases are metres on an adult and follow the figure's size."""
    def __init__(self, f, torso, arm, leg=None, arm_end=2.0, leg_end=None, neck=(1.35, 1.35, .035, .0), vee=None, skirt=None, hem=None, extra=None, slit=.010, hang=True, top=None):
        self.__dict__.update(f=f, torso=torso, arm=arm, leg=leg, arm_end=arm_end, leg_end=leg_end, neck=neck, vee=vee, sk=skirt, hem=hem, extra=extra, slit=slit, hang=hang, top=top); self.q = f.q; self.L = [[np.linalg.norm(c[1] - c[0]), np.linalg.norm(c[2] - c[1])] for c in f.chain]; self.aw = girth(f, f.waist)[0] + .045 * self.q

    def u(self, z):                                       # 0 crotch, 1 waist, 2 neck
        f = self.f; return np.interp(z, [f.crotch, f.waist, f.neck["z"]], [0, 1, 2])

    def limb(self, P, base):
        k = np.where(P[:, 0] >= 0, base, base + 1); t = np.zeros(len(P)); L = np.zeros(len(P))
        for i in (base, base + 1):
            m = k == i
            if m.any(): t[m] = self.f.along(P[m], i)[0]; L[m] = np.where(t[m] < 1, *self.L[i])
        return t, L

    def field(self, i):
        f, q, P, H, D, reg = self.f, self.q, i["P"], i["H"], i["D"], i["reg"]; wa, wl = reg[:, :2].sum(1), reg[:, 2:].sum(1); ok = i["ok"]; ta = np.zeros(len(P)); tl = np.zeros(len(P)); La = np.ones(len(P)); ta[ok], La[ok] = self.limb(H[ok], 0); tl[ok], _ = self.limb(H[ok], 2)
        ea, el = self.arm(ta), self.leg(tl) if self.leg else 0
        if self.hang: ea = np.minimum(ea, .016); el = np.minimum(el, .016 + .016 * smooth(.45, .10, tl)) if self.leg else 0
        e = self.torso(self.u(np.where(ok, H[:, 2], 0))) * (1 - wa - (wl if self.leg else 0)) + ea * wa + el * wl; v = D - e * q
        tp, Lp = self.limb(P, 0); v = np.where(wa > .5, np.maximum(v, (tp - self.arm_end) * Lp - .02 * q), v); v = np.maximum(v, P[:, 2] - f.neck["z"] - .05 * q)
        if self.leg_end is not None: tq, Lq = self.limb(P, 2); v = np.where(wl > .5, np.maximum(v, (tq - self.leg_end) * Lq - .02 * q), v)
        if self.top is not None: v = np.where(wa > .3, .05, np.maximum(v, P[:, 2] - self.top - .02 * q))      # trousers: no arms, and nothing above the waistband
        if self.hang:
            for k in range(2 if self.top is not None else 0, 4 if self.leg else 2):
                m = P[:, 0] * (1 if k % 2 == 0 else -1) > -.02; v[m] = T.smin(v[m], f.tube(P[m], k, self.leg if k > 1 else self.arm, (self.leg_end or 2) if k > 1 else self.arm_end, .02 * q), .018 * q)
        if self.leg and self.slit: v = np.where(P[:, 2] < f.crotch - .012 * q, np.maximum(v, self.slit * q - np.abs(P[:, 0])), v)
        if self.sk: v = np.where(wa > .5, v, T.smin(v, self.skirt(P), .012 * q))
        return v if self.extra is None else self.extra(P, v)

    def skirt(self, P):
        s = self.sk; zw, zh = s["zw"], s["zh"]; k = np.clip((zw - P[:, 2]) / (zw - zh), 0, 1.2); m = s.get("shape", lambda x: x ** .75)(k); a = s["a"][0] + (s["a"][1] - s["a"][0]) * m; b = s["b"][0] + (s["b"][1] - s["b"][0]) * m; y = P[:, 1] - s["y"]; th = np.arctan2(P[:, 0], -y); r = np.hypot(P[:, 0] / a, y / b); w = s["amp"] * np.clip(k, 0, 1) ** .6 * (np.cos(s["n"] * th + .6 * np.sin(3 * th)) * .75 + .25 * np.cos(2 * s["n"] * th + 1)); v = (r - 1 - w) * np.minimum(a, b) * .85
        if "fold" in s: v = v + s["fold"](P, k)
        return v + np.clip(P[:, 2] - zw, 0, None) * 1.6

    def cut(self, P):
        f, q, n = self.f, self.q, self.f.neck; H, F, _ = f.tree.near(P); reg = (f.reg[f.tree.T[F]] * f.tree.bary(H, F)[..., None]).sum(1); wa, wl = reg[:, :2].sum(1), reg[:, 2:].sum(1); rx, ry, df, db = self.neck; zc = n["z"] + .03 * q; y = P[:, 1] - n["y"]; rz = np.where(y < 0, .03 + df, .03 + db) * q; e = np.sqrt((P[:, 0] / (n["rx"] * rx)) ** 2 + (y / (n["ry"] * ry)) ** 2 + (np.minimum(P[:, 2] - zc, 0) / rz) ** 2); c = (e - 1) * n["rx"] * rx; c = np.where((P[:, 2] > n["z"] - .25 * q), c, 1.0)
        wa = np.where((np.abs(P[:, 0]) > self.aw) & (P[:, 2] > f.waist - .02 * q), 1.0, wa)
        if self.vee: zv, w = self.vee; c = np.where((y < .3 * n["ry"]) & (P[:, 2] > zv - .05 * q), np.minimum(c, (np.abs(P[:, 0]) - w * (P[:, 2] - zv)) * .9), c)
        t, L = self.limb(P, 0); c = np.where(wa > .5, np.minimum(c, (self.arm_end - t) * L), c)
        if self.leg_end is not None: t, L = self.limb(P, 2); c = np.where(wl > .5, np.minimum(c, (self.leg_end - t) * L), c)
        if self.top is not None: c = np.minimum(c, self.top - P[:, 2])
        if self.hem is not None: c = np.where(wa > .5, c, np.minimum(c, P[:, 2] - self.hem))
        return c


def girth(f, z, lift=0.0):
    V = f.tree.V; m = (np.abs(V[:, 2] - z) < .014 * f.q) & (f.reg[:, :2].sum(1) < .15); r = V[m]; return np.abs(r[:, 0]).max() + lift, np.ptp(r[:, 1]) / 2 + lift, (r[:, 1].max() + r[:, 1].min()) / 2


def box(f, x=None, lo=None, hi=None, y=(-.32, .34)):
    V = f.tree.V[f.reg[:, :2].sum(1) > .5]; q = f.q; return ((-(x or np.abs(V[:, 0]).max() + .02), y[0] * max(q, .6), (lo if lo is not None else -.05)), ((x or np.abs(V[:, 0]).max() + .02), y[1] * max(q, .6), hi or f.neck["z"] + .09 * q))


def wrist(g, t, w, part, thick=.005, ribs=0, flare=0, k0=0, n=22, lift=0.0, far=.13):
    for k in (k0, k0 + 1): p, ax = g.f.at(k, t); L = w * g.q; g.band(p, ax, -L, 0, part, thick * g.q, lift, far * g.q, n, ribs * g.q, g.sleeve[k - k0] if k0 == 0 else None, flare * g.q, 3 if w > .03 else 2)


def outer(f, P, k0):
    """How far round a limb: 1 on its outer/upper side; and the position along it."""
    c = np.full(len(P), -1.0); s = np.zeros(len(P))
    for i in (k0, k0 + 1):
        m = (P[:, 0] >= 0) == (i % 2 == 0)
        if not m.any(): continue
        t, ax, d = f.along(P[m], i); r = unit(P[m] - ax); o = np.array([1.0 if i % 2 == 0 else -1.0, 0, 0]) if k0 else UP; o = unit(o - d * (d @ o)[:, None]); c[m] = (r * o).sum(1); s[m] = t
    return c, s


def armof(f, P):
    H, F, _ = f.tree.near(P); r = (f.reg[f.tree.T[F]] * f.tree.bary(H, F)[..., None]).sum(1); return r[:, :2].sum(1), r[:, 2:].sum(1)


def bow(g, fr, s, part, tails=(.16, .19), knot=None):
    R = [(.004, -.012), (.03, -.022), (.066, -.036), (.082, -.012), (.080, .022), (.062, .040), (.03, .024), (.004, .012)]
    for a, L in ((-1, tails[0]), (1, tails[1])):
        g.patch(fr, [(x * s * a, y * s) for x, y in [(0, 0), (.020, -.004), (.050, -L * .97), (.030, -L * .90), (.008, -L)]][::a], part, .008, .02)
    for a in (-1, 1): g.puff(fr, [(x * s * a, y * s) for x, y in R][::a], part, .020 * s, .022 * s, .008)
    g.puff(fr, [(x * s, y * s) for x, y in [(-.015, -.016), (.015, -.016), (.018, 0), (.015, .016), (-.015, .016), (-.018, 0)]], knot or part, .014 * s, .010 * s, .020)


def rect(w, h, x=0, y=0, c=0.0): return [(x - w, y - h + c), (x - w + c, y - h), (x + w - c, y - h), (x + w, y - h + c), (x + w, y + h), (x - w, y + h)]


def pocket(g, fr, w, h, part, flap, button=None, lift=.007):
    q = g.q; g.patch(fr, [(a * q, b * q) for a, b in rect(w, h, 0, 0, .012)], part, lift * q); g.patch(fr, [(a * q, b * q) for a, b in [(-w * 1.06, h * .30), (0, h * .16), (w * 1.06, h * .30), (w * 1.06, h * 1.12), (-w * 1.06, h * 1.12)]], flap, lift * 1.9 * q)
    if button: b = dict(fr); b["o"] = fr["o"] + fr["v"] * h * .42 * q; h_, _ = g.tree.ray(b["o"] + fr["out"] * .1, -fr["out"], .3); b["o"] = (b["o"] if h_ is None else h_) + fr["out"] * lift * 1.8 * q; g.button(b, .0085 * q, button, .004 * q)


def zipper(g, path, part, pull, w=.010):
    q = g.q; x, z = path[0]; fr = g.front(x, z); P = [((a - x), (b - z)) for a, b in path]; k = []
    for a, b in zip(P[:-1], P[1:]): n = max(2, int(np.hypot(b[0] - a[0], b[1] - a[1]) / (.02 * q))); k += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    k.append(P[-1]); g.strip(fr, k, w * q, part, .0045 * q); d = dict(fr); d["o"] = fr["o"] + fr["out"] * .006 * q; g.puff(d, [(a * q, b * q) for a, b in [(-.0065, -.034), (.0065, -.034), (.008, -.006), (.004, .002), (-.004, .002), (-.008, -.006)]], pull, .006 * q, .004 * q)


# ---- the ten patterns ----
def F_baby(f, col):
    """F42 Cloud footed sleeper"""
    q = f.q; g = Garment(f, "Molnsovdrakt", dict(tyg=(.735, .445, .475), kant=(.70, .41, .445), zip=CREAM, moln=(.95, .89, .79), stygn=(.80, .70, .60)))
    c = Cut(f, lerp((0, .030), (1, .036), (1.6, .022), (2, .014)), lerp((0, .024), (1.2, .036), (1.72, .034), (1.88, .004)), lerp((0, .030), (1, .034), (1.8, .026), (2.3, .022)), 1.93, slit=0, hang=False, neck=(1.20, 1.2, .016, .002))
    g.cloth(c.field, c.cut, box(f), .0036, 2300, .004, fill=True); g.collar("kant", lambda s: .016 * q, .012 * q, .006 * q, close=True, steps=2, down=.2); wrist(g, 1.93, .034, "kant", .007, .0022)
    n = f.neck; zt = g.neckloop()[0, 2]; zipper(g, [(.030 * q, zt - .014 * q), (.052 * q, zt - .12 * q), (.062 * q, zt - .27 * q)], "zip", "zip", .013); fr = g.front(-.062 * q, zt - .105 * q)
    b = [(-.050, -.022), (.050, -.022), (.060, -.008), (.052, .008), (.036, .012), (.028, .030), (.006, .036), (-.014, .028), (-.022, .014), (-.040, .012), (-.058, .002), (-.060, -.012)]; g.patch(fr, [(x * q, y * q) for x, y in b], "moln", .008 * q, .012)
    return g.build(col, None, 1024)


def M_baby(f, col):
    """M42 Moon footed sleeper"""
    q = f.q; g = Garment(f, "Mansovdrakt", dict(tyg=(.205, .225, .385), kant=(.165, .185, .33), zip=GREY))
    c = Cut(f, lerp((0, .030), (1, .036), (1.6, .022), (2, .014)), lerp((0, .024), (1.2, .036), (1.72, .034), (1.88, .004)), lerp((0, .030), (1, .034), (1.8, .026), (2.3, .022)), 1.93, slit=0, hang=False, neck=(1.20, 1.2, .016, .002))
    g.cloth(c.field, c.cut, box(f), .0036, 2300, .004, fill=True); g.collar("kant", lambda s: .018 * q, .014 * q, .006 * q, close=True, steps=2, down=.2); wrist(g, 1.93, .036, "kant", .007, .0022); zt = g.neckloop()[0, 2]; zipper(g, [(0, zt - .014 * q), (0, zt - .30 * q)], "zip", "zip", .013); r = np.random.default_rng(4)
    for p, m in g.scatter(.078 * q, seed=5, keep=lambda p: abs(p[0]) > .03 * q or p[1] > .02): g.stamp(p, m, .021 * q, T.moon, (.95, .70, .25), r.uniform(-.5, .5))
    return g.build(col, None, 1024)


def F_child(f, col):
    """F90 Holly velvet dress"""
    q = f.q; g = Garment(f, "Jarneksklanning", dict(tyg=(.115, .285, .175), krage=(.95, .89, .79), kant=(.085, .225, .135))); zw = f.waist; zh = f.J["calf_l"][2] + .050; a, b, y = girth(f, zw, .013 * q)
    c = Cut(f, lerp((0, .02), (1, .013), (1.5, .018), (2, .012)), lerp((0, .034), (.25, .030), (1, .026), (1.55, .042), (1.76, .036), (1.89, .001)), None, 1.93, neck=(1.18, 1.18, .024, .002), skirt=dict(zw=zw, zh=zh, a=(a, .262), b=(b, .222), y=y, n=13, amp=.085), hem=zh)
    g.cloth(c.field, c.cut, box(f, lo=zh - .03), .0056, 1900, .004); wrist(g, 1.93, .036, "kant", .006); g.band((0, y, zw), UP, -.012 * q, .012 * q, "kant", .004 * q, -.001, .24, 36, src=g.trunk)
    g.collar("krage", lambda s: (.056 + .016 * abs(math.sin(s * math.pi * 9))) * q * smooth(0, .05, min(s, 1 - s) + .02), .012 * q, .008 * q, n=72, ends=(1, 72), down=.45)
    red, lf, st = (.80, .17, .13), (.47, .55, .29), (.36, .33, .16)
    for i in range(9):
        th = (i + .5) * 2 * math.pi / 9; d = np.array([math.sin(th), -math.cos(th), 0]); p, n = g.tree.ray(np.array([0, y, zh + .078 * q]) + d * .5, -d, .5)
        if p is None: continue
        S = .062 * q; put = lambda s, c_: g.stamp(p, d, S, s, c_)
        put(T.line([(-1.15, .10), (-.75, -.22), (-.3, -.36), (0, -.38), (.3, -.36), (.75, -.22), (1.15, .10)], .035), st)
        for sx in (-1, 1): put(T.anyof(T.leaf(.30, .15, sx * .42, -.10, sx * .9), T.leaf(.30, .15, sx * .80, .14, sx * 1.2), T.leaf(.26, .13, sx * 1.12, .34, sx * 1.3), T.leaf(.26, .12, sx * .62, -.48, sx * -.35)), lf); put(T.anyof(T.disc(.125, sx * .16, -.10), T.disc(.125, sx * .06, .12), T.disc(.115, sx * 1.02, -.06)), red)
    def paint(P, N, pt, C):
        m = (pt == 0) & (np.abs(P[:, 2] - zh - .022 * q) < .0055 * q); C[m] = (.93, .87, .76); return C
    return g.build(col, paint, 2048, (zw, zh))


def M_child(f, col):
    """M90 Astronaut suit"""
    q = f.q; OR = (.93, .47, .13); g = Garment(f, "Astronautdrakt", dict(tyg=(.875, .835, .785), orange=OR, bla=NAVY, zip=(.52, .52, .54), ficka=(.845, .80, .75), marke=(.16, .24, .50))); zw = f.waist - .02 * q
    c = Cut(f, lerp((0, .034), (.6, .036), (1, .016), (1.35, .034), (2, .016)), lerp((0, .028), (1, .034), (1.6, .040), (1.78, .032), (1.90, .002)), lerp((0, .034), (1, .034), (1.6, .040), (1.80, .034), (1.93, .004)), 1.94, 1.97, neck=(1.32, 1.32, .018, .0))
    g.cloth(c.field, c.cut, box(f), .0058, 1700, .009); wrist(g, 1.94, .034, "ficka", .006); wrist(g, 1.97, .034, "ficka", .006, k0=2); y = girth(f, zw)[2]; g.band((0, y, zw), UP, -.019 * q, .019 * q, "bla", .008 * q, .001, .26, 36, src=g.trunk)
    g.collar("orange", lambda s: .008 * q, .034 * q, .004 * q, close=True, steps=2, down=.2, flip=.009 * q); zt = g.neckloop()[0, 2]; zipper(g, [(0, zt - .012 * q), (0, zw + .022 * q)], "zip", "zip"); zipper(g, [(0, zw - .022 * q), (0, f.crotch + .015 * q)], "zip", "zip")
    fr = g.front(0, zw); fr["o"] = fr["o"] + fr["out"] * .010 * q; g.buckle(fr, .028 * q, .024 * q, .008 * q, "zip")
    for k, s in ((2, 1), (3, -1)): p, _ = f.at(k, .42); pocket(g, g.frame(p, (s * .80, -.62, 0)), .044, .048, "ficka", "ficka")
    fr = g.front(.066 * q, f.neck["z"] - .115 * q); g.patch(fr, [(x * q, y_ * q) for x, y_ in [(-.036, -.026), (.036, -.026), (.040, -.020), (.005, .040), (-.005, .040), (-.040, -.020)]], "marke", .007 * q, .012); o = fr["o"] + fr["v"] * .002 * q; k = 5
    g.stamp(o, fr["out"], .024 * q, T.polygon([(-.55, -.85), (-.28, -.55), (.28, -.55), (.55, -.85), (.5, -.35), (.26, 0), (.24, .55), (0, 1.05), (-.24, .55), (-.26, 0), (-.5, -.35)]), (.95, .93, .90), part=k); g.stamp(o, fr["out"], .024 * q, T.disc(.15, 0, .32), (.93, .47, .13), part=k)

    def paint(P, N, pt, C):
        wa, wl = armof(f, P); ca, ta = outer(f, P, 0); cl, tl = outer(f, P, 2); m = (pt == 0) & (wa > .4) & (ca > .955) | (pt == 0) & (wa <= .4) & (np.abs(P[:, 1] - f.neck["y"] - .012 * q) < .014 * q) & (P[:, 2] > f.J["upperarm_l"][2] - .02 * q); m |= (pt == 0) & (wa < .4) & (P[:, 2] < zw - .01) & (cl > .965) & (wl > .2); C[m] = OR; return C
    return g.build(col, paint, 2048)


def F_teen(f, col):
    """F85 Gold star dance dress"""
    q = f.q; Y = (.915, .665, .145); g = Garment(f, "Stjarnklanning", dict(tyg=Y, arm=(.95, .84, .68), skarp=(.83, .55, .085))); zw = f.waist; zh = f.J["calf_l"][2] + .045; a, b, y = girth(f, zw, .012 * q)
    c = Cut(f, lerp((0, .02), (1, .012), (1.5, .013), (2, .010)), lerp((0, .034), (.12, .062), (.38, .080), (.56, .058), (.67, .006)), None, .71, neck=(1.62, 1.55, .055, .012), skirt=dict(zw=zw, zh=zh, a=(a, .315), b=(b, .265), y=y, n=14, amp=.09), hem=zh)
    g.cloth(c.field, c.cut, box(f, lo=zh - .03), .0062, 2100, .004); wrist(g, .71, .026, "skarp", .006); g.band((0, y, zw), UP, -.020 * q, .020 * q, "skarp", .006 * q, 0, .26, 36, src=g.trunk); g.collar("skarp", lambda s: .009 * q, .0, .005 * q, close=True, steps=2); bow(g, g.front(.062 * q, zw), q * 1.45, "skarp", (.150, .175)); r = np.random.default_rng(8)
    for p, n in g.scatter(.058 * q, seed=9, keep=lambda p: zh + .02 < p[2] < zw - .12 * q): g.stamp(p, n, r.choice([.010, .014, .020]) * q, T.polygon(STAR), (1.0, .91, .55), r.uniform(-.4, .4))

    def paint(P, N, pt, C):
        wa, _ = armof(f, P); m = (pt == 0) & (wa > .45); C[m] = (.95, .84, .68); k = smooth(zw - .1, zh, P[:, 2])[:, None] * .35 * ((pt == 0) & ~m)[:, None]; return C * (1 - k) + np.array([.97, .78, .36]) * k
    return g.build(col, paint, 2048, (zw, zh))


def M_teen(f, col):
    """M81 Skateboard hoodie"""
    q = f.q; g = Garment(f, "Skatehoodie", dict(tyg=(.615, .435, .735), mudd=(.545, .375, .665), snore=(.94, .89, .82), svart=(.16, .155, .175), ficka=(.585, .405, .705), luva=(.60, .42, .72))); zh = f.crotch - .005 * q; a, b, y = girth(f, zh + .06 * q, .03 * q)
    c = Cut(f, lerp((0, .034), (.5, .046), (1, .040), (1.6, .030), (2, .018)), lerp((0, .036), (1, .042), (1.55, .048), (1.74, .040), (1.88, .001)), None, 1.94, neck=(1.42, 1.42, .045, .010), hem=zh, skirt=dict(zw=f.waist, zh=zh, a=(a, a), b=(b, b), y=y, n=5, amp=.0))
    g.cloth(c.field, c.cut, box(f, lo=zh - .03), .0064, 1300, .011); wrist(g, 1.94, .055, "mudd", .008, .0025); g.band((0, y, zh), UP, 0, .055 * q, "mudd", .007 * q, 0, .30, 56, .0025 * q, rows=3, src=g.trunk)
    C = g.neckloop(40); s = np.arange(40) / 40; k = (1 - np.cos(2 * math.pi * s)) / 2; o = unit((C - [0, C[:, 1].mean(), 0]) * [1, 1, 0]); g.tube(C + o * (.010 + .034 * k ** 1.5)[:, None] * q + UP * (.012 - .034 * k ** 2)[:, None] * q, "luva", (.021 + .024 * k) * q, (.018 + .038 * k ** 2) * q, 9); g.tube(C + o * (.004 + .010 * k)[:, None] * q + UP * (.022 + .012 * k)[:, None] * q, "mudd", (.012 + .008 * k) * q, (.012 + .012 * k) * q, 8)
    zf = C[0, 2]
    for sx, L in ((-1, .070), (1, .080)): fr = g.front(sx * .034 * q, zf - .018 * q); g.strip(fr, [(0, 0), (sx * .003 * q, -L * .5 * q), (sx * .002 * q, -L * q)], .0085 * q, "snore", .009 * q); g.strip(fr, [(sx * .002 * q, -L * q), (sx * .002 * q, -(L + .018) * q)], .012 * q, "snore", .012 * q)
    fr = g.front(0, zh + .135 * q); g.patch(fr, [(x * q, y_ * q) for x, y_ in [(-.115, -.058), (.115, -.058), (.115, -.020), (.070, .062), (-.070, .062), (-.115, -.020)]], "ficka", .009 * q)
    fr = g.front(0, zf - .185 * q); ca, sa = math.cos(.42), math.sin(.42); rot = lambda P: [((x * ca - y_ * sa) * q, (x * sa + y_ * ca) * q) for x, y_ in P]; cap = lambda L, r: [(L * sg + r * math.cos(t), r * math.sin(t)) for sg, t0 in ((1, -math.pi / 2), (-1, math.pi / 2)) for t in np.linspace(t0, t0 + math.pi, 7)]
    g.patch(fr, rot(cap(.066, .0225)), "snore", .004 * q, .012)
    for x in (-.046, .046): g.patch(fr, rot([(x + .0125 * math.cos(t), -.031 + .0125 * math.sin(t)) for t in np.arange(10) * .628]), "snore", .008 * q, .01); g.patch(fr, rot([(x + .0045 * math.cos(t), -.031 + .0045 * math.sin(t)) for t in np.arange(8) * .785]), "svart", .010 * q, .01)
    g.patch(fr, rot(cap(.066, .0175)), "svart", .008 * q, .012)

    def paint(P, N, pt, C):
        wa, _ = armof(f, P); c_, t = outer(f, P, 0); ph = np.arccos(np.clip(c_, -1, 1)); m = (pt == 0) & (wa > .5) & (ph < .62) & (t > .22) & (t < 1.80); side = (P[:, 1] > np.where(P[:, 0] > 0, f.chain[0][0][1], f.chain[1][0][1])); s_ = np.where(side, ph, -ph); chk = (np.floor(t / .115) + np.floor((s_ + 5 * .62) / .62)) % 2 == 0; C[m & chk] = (.94, .89, .82); C[m & ~chk] = (.16, .155, .175); return C
    return g.build(col, paint, 2048)


def M_teen_jeans(f, col):
    """M82 Purple stitch jeans"""
    q = f.q; LILA = np.array([.60, .36, .74]); g = Garment(f, "Jeans", dict(tyg=(.205, .19, .21), linning=(.18, .167, .185), uppslag=(.44, .425, .45), lila=LILA, knapp=(.80, .79, .78))); zt = f.waist - .012 * q
    c = Cut(f, lerp((0, .018), (.5, .013), (1, .010)), lerp((0, .02), (2, .02)), lerp((0, .020), (.4, .026), (1, .034), (1.5, .040), (1.95, .040)), leg_end=1.90, top=zt)
    g.cloth(c.field, c.cut, box(f, x=.42, hi=zt + .05 * q), .0066, 1300, .010, gap=.009); y = girth(f, zt)[2]; g.band((0, y, zt), UP, -.036 * q, 0, "linning", .004 * q, 0, .27, 40, src=g.trunk)
    for k, sx in ((2, 1), (3, -1)): V, F = g.tree.V, g.tree.T; one = T.Tree(V, F[(V[F][:, :, 0].mean(1) * sx > 0)]); p, ax = f.at(k, 1.90); g.band(p, ax, -.070 * q, 0, "uppslag", .009 * q, 0, .19 * q, 26, src=one, rows=3)      # each cuff is measured on its own leg
    g.button(g.front(0, zt - .018 * q), .010 * q, "knapp", .006 * q); p, _ = f.at(2, .36); fr = g.frame(p, (1, -.25, 0)); g.strip(fr, [(x * q, z * q) for x, z in [(-.030, .040), (-.034, -.010), (-.018, -.040), (.018, -.040), (.034, -.010), (.030, .040)]], .017 * q, "linning", .012 * q)

    def paint(P, N, pt, C):
        ca, t = outer(f, P, 2); m = pt == 0; r = np.arccos(np.clip(ca, -1, 1)) * .085; w = .0016; dash = lambda s: (s / .011) % 1 < .68; x, z = np.abs(P[:, 0]) / q, (zt - P[:, 2]) / q; fr_ = N[:, 1] < -.2
        side = (np.abs(r - .010) < w) & (t > .10) & dash(P[:, 2]); e = np.hypot((x - .150) / .075, (z - .020) / .085); arc = fr_ & (z > .03) & (x < .150) & ((np.abs(e - 1) * .08 < w) | (np.abs(e - 1.09) * .08 < w)) & dash(z + x)
        xs = P[:, 0] / q; fly = fr_ & (z > .03) & (((np.abs(xs - .026) < w) & (z < .115)) | ((np.abs(np.hypot(xs, z - .115) - .026) < w) & (z >= .115) & (xs > 0))) & dash(z); C[m & (side | arc | fly)] = LILA; b = (pt == 1) & ((np.abs(z - .006) < w) | (np.abs(z - .030) < w)) & dash(np.arctan2(P[:, 0], P[:, 1] - y) * .16); C[b] = LILA; return C
    return g.build(col, paint, 2048)


def F_adult(f, col):
    """F70 Olive utility jumpsuit"""
    q = f.q; g = Garment(f, "Jumpsuit", dict(tyg=(.425, .450, .275), kant=(.385, .410, .245), ficka=(.41, .435, .262), guld=GOLD)); zw = f.waist; n = f.neck; zv = n["z"] - .115 * q
    c = Cut(f, lerp((0, .026), (.5, .030), (.92, .012), (1.05, .012), (1.35, .024), (2, .012)), lerp((0, .022), (.3, .028), (.7, .034)), lerp((0, .030), (.5, .040), (1, .036), (1.55, .046), (1.78, .040), (1.90, .003)), .66, 1.93, neck=(1.30, 1.32, .026, .002), vee=(zv, .62))
    g.cloth(c.field, c.cut, box(f, x=.42), .0068, 1700, .011); wrist(g, .66, .050, "kant", .009, flare=.004); wrist(g, 1.93, .036, "kant", .007, .0015, k0=2); y = girth(f, zw)[2]; g.band((0, y, zw), UP, -.021 * q, .021 * q, "kant", .008 * q, .001, .26, 40, src=g.trunk)
    g.collar("kant", lambda s: (.046 + .030 * smooth(.16, .03, min(s, 1 - s))) * q, lambda s: .022 * q * smooth(.02, .16, min(s, 1 - s)), .008 * q, n=56, ends=(1, 56), down=.25); zipper(g, [(0, zv - .006 * q), (0, zw + .024 * q)], "guld", "guld")
    fr = g.front(0, zw); fr["o"] = fr["o"] + fr["out"] * .011 * q; g.buckle(fr, .031 * q, .028 * q, .008 * q, "guld")
    for sx in (-1, 1):
        pocket(g, g.front(sx * .072 * q, zw + .155 * q), .044, .040, "ficka", "kant", "guld"); fr = g.front(sx * .105 * q, zw - .105 * q); g.strip(fr, [(-sx * .040 * q, .070 * q), (-sx * .020 * q, .020 * q), (sx * .030 * q, -.020 * q)], .008 * q, "kant", .004 * q)
        for x in (.085,): g.patch(g.front(sx * x * q, zw), rect(.007 * q, .029 * q), "ficka", .014 * q)
    return g.build(col, None, 2048)


def M_adult(f, col):
    """M39 Mechanic coverall"""
    q = f.q; OR = (.885, .435, .155); g = Garment(f, "Overall", dict(tyg=(.225, .265, .40), kant=(.195, .23, .36), ficka=(.215, .25, .385), guld=GOLD, orange=OR)); zw = f.waist - .03 * q; n = f.neck; zv = n["z"] - .125 * q; zy = f.J["upperarm_l"][2] - .055 * q
    c = Cut(f, lerp((0, .030), (.5, .034), (.9, .020), (1.4, .028), (2, .013)), lerp((0, .026), (1, .034), (1.7, .036), (1.9, .024)), lerp((0, .030), (.5, .034), (1, .032), (1.6, .032), (1.95, .036)), 1.92, 1.90, neck=(1.28, 1.30, .022, .0), vee=(zv, .60))
    g.cloth(c.field, c.cut, box(f), .0072, 1900, .009, gap=.010); wrist(g, 1.92, .050, "kant", .006); wrist(g, 1.90, .055, "kant", .010, k0=2, n=26, far=.17); y = girth(f, zw)[2]; g.band((0, y, zw), UP, -.016 * q, .016 * q, "kant", .003 * q, -.002, .29, 40, src=g.trunk)
    g.collar("kant", lambda s: (.042 + .026 * smooth(.16, .03, min(s, 1 - s))) * q, lambda s: .024 * q * smooth(.02, .16, min(s, 1 - s)), .008 * q, n=56, ends=(1, 56), down=.25); zipper(g, [(0, zv - .006 * q), (0, f.crotch + .05 * q)], "guld", "guld")
    for sx in (-1, 1): pocket(g, g.front(sx * .085 * q, zy - .075 * q), .044, .040, "ficka", "kant"); p, _ = f.at(2 if sx > 0 else 3, .50); pocket(g, g.frame(p, (sx * .85, -.55, 0)), .052, .066, "ficka", "kant"); fr = g.front(sx * .125 * q, zw - .085 * q); g.strip(fr, [(-sx * .030 * q, .060 * q), (sx * .022 * q, -.030 * q)], .009 * q, "kant", .004 * q)

    def paint(P, N, pt, C):
        wa, _ = armof(f, P); m = (pt == 0) & (P[:, 2] > zy) & (wa < .55); C[m] = OR; e = (pt == 0) & (wa < .55) & (np.abs(P[:, 2] - zy) < .003); C[e] = (.12, .14, .24); return C
    return g.build(col, paint, 2048)


def F_elder(f, col):
    """F80 Velvet brooch gown"""
    q = f.q; g = Garment(f, "Sammetsklanning", dict(tyg=(.375, .135, .325), kant=(.32, .11, .28), guld=(.87, .66, .27), mitt=(.72, .47, .15))); zw = f.waist; zh = f.J["foot_l"][2] + .075; a, b, y = girth(f, zw, .014 * q); bx, bz = .085 * q, zw - .004

    def fold(P, k):                                       # draped folds run out from the brooch
        r = np.hypot(P[:, 0] - bx, bz - P[:, 2]); t = np.arctan2(P[:, 0] - bx, bz - P[:, 2]); return -.011 * q * np.cos(11 * t) * smooth(.02, .16, r) * smooth(.75, .35, k) * smooth(1.25, .85, np.abs(t)) * (P[:, 1] < y)
    c = Cut(f, lerp((0, .022), (1, .013), (1.5, .015), (2, .012)), lerp((0, .020), (.8, .018), (1.0, .022), (1.2, .038), (1.42, .064)), None, 1.38, neck=(1.45, 1.45, .050, .006), skirt=dict(zw=zw, zh=zh, a=(a, .315), b=(b, .265), y=y, n=12, amp=.075, shape=lambda x: x ** .62, fold=fold), hem=zh)
    g.cloth(c.field, c.cut, box(f, lo=zh - .03), .0072, 2500, .006); g.band((0, y, zw), UP, -.012 * q, .012 * q, "kant", .005 * q, .001, .29, 40, src=g.trunk); C = g.neckloop(56); g.collar("tyg", lambda s: (.050 + .022 * math.cos(2 * math.pi * s)) * q, .004 * q, .014 * q, n=56, close=True, C=C, down=.4); g.collar("kant", lambda s: (.022 + .010 * math.cos(2 * math.pi * s)) * q, .006 * q, .022 * q, n=56, close=True, C=C, down=.4)
    fr = g.normal_frame(g.front(bx, bz)); fr["o"] = fr["o"] + fr["out"] * .008 * q
    for i in range(6): t = i * math.pi / 3; g.puff(fr, [((.021 * math.sin(t) + .0135 * math.cos(s)) * q, (.021 * math.cos(t) + .0135 * math.sin(s)) * q) for s in np.arange(9) * .698], "guld", .009 * q, .010 * q, 0, .012)
    fr["o"] = fr["o"] + fr["out"] * .006 * q; g.puff(fr, [(.0095 * q * math.cos(s), .0095 * q * math.sin(s)) for s in np.arange(8) * .785], "mitt", .009 * q, .006 * q, 0, .012)
    return g.build(col, None, 2048, (zw, zh), tone=.05)


def M_elder(f, col):
    """M80 Plaid robe"""
    q = f.q; BL, RD = np.array([.185, .205, .335]), np.array([.50, .185, .215]); g = Garment(f, "Morgonrock", dict(tyg=BL, kant=(.17, .19, .325), skarp=(.20, .225, .375))); zw = f.waist; zh = f.J["calf_l"][2] - .17; a, b, y = girth(f, zw, .018 * q); n = f.neck; zv = zw + .085 * q
    c = Cut(f, lerp((0, .034), (1, .018), (1.5, .024), (2, .014)), lerp((0, .028), (1, .036), (1.7, .046), (1.9, .048)), None, 1.80, neck=(1.34, 1.36, .02, .0), vee=(zv, .42), skirt=dict(zw=zw, zh=zh, a=(a, .262), b=(b, .222), y=y, n=8, amp=.030, shape=lambda x: x ** .6), hem=zh)
    g.cloth(c.field, c.cut, box(f, lo=zh - .03), .0072, 2100, .006, gap=.011); wrist(g, 1.80, .075, "kant", .012, flare=.004, n=24, far=.16); g.collar("kant", lambda s: (.034 + .040 * smooth(.0, .22, min(s, 1 - s))) * q, lambda s: .020 * q * smooth(.10, .30, min(s, 1 - s)), .012 * q, n=64, close=True, down=.15)
    fr = g.front(.012 * q, zv); g.strip(fr, [(0, -t * q) for t in np.linspace(0, (zv - zh) / q - .004, 30)], .030 * q, "kant", .007 * q); g.band((0, y, zw), UP, -.024 * q, .024 * q, "skarp", .010 * q, .006, .31, 40, src=g.trunk)
    for sx in (-1, 1): fr = g.front(sx * .135 * q, zw - .165 * q); g.patch(fr, [(x * q, y_ * q) for x, y_ in rect(.058, .066, 0, 0, .012)], "kant", .009 * q); g.patch(fr, [(x * q, y_ * q) for x, y_ in rect(.060, .013, 0, .060)], "skarp", .014 * q)
    fr = g.front(.022 * q, zw); fr["o"] = fr["o"] + fr["out"] * .012 * q
    for x0, x1, L in ((-.006, -.030, .30), (.012, .044, .36)): g.strip(fr, [((x0 + (x1 - x0) * t) * q, -L * t * q) for t in np.linspace(0, 1, 16)], .040 * q, "skarp", .010 * q)
    g.puff(fr, [(x * q, y_ * q) for x, y_ in [(-.026, -.026), (.010, -.032), (.034, -.014), (.030, .024), (-.006, .032), (-.032, .014)]], "skarp", .022 * q, .018 * q, .006)

    def paint(P, N, pt, C):
        wa, _ = armof(f, P); ar = wa > .5; ca, t = outer(f, P, 0); u = np.where(ar, np.arccos(np.clip(ca, -1, 1)) * .062, np.arctan2(P[:, 0], -(P[:, 1] - y)) * .185) / q; v = np.where(ar, t * .24, P[:, 2]) / q; s = .092; bx = (np.floor(u / s * 2 + .5) % 2 == 0); by = (np.floor(v / s * 2 + .5) % 2 == 0); m = pt == 0; K = BL * (1 - (bx * .5 + by * .5)[:, None]) + RD * (bx * .5 + by * .5)[:, None]; K = np.where((bx & by)[:, None], RD, K); fine = lambda x, o, w: np.abs((x / s + o) % 1 - .5) < w
        K = np.where((fine(u, .5, .014) | fine(v, .5, .014))[:, None], K * .55 + np.array([.80, .66, .45]) * .45, K); K = np.where((fine(u, .0, .012) | fine(v, .0, .012))[:, None], K * .6 + np.array([.70, .30, .30]) * .4, K); C[m] = K[m]; return C
    return g.build(col, paint, 2048, (zw, zh), tone=.05)


PLAN = {"F_baby": (F_baby, ["Body"]), "M_baby": (M_baby, ["Body"]), "F_child": (F_child, ["Drakt"]), "M_child": (M_child, ["Drakt"]), "F_teen": (F_teen, ["Drakt"]), "M_teen": (M_teen, ["Drakt"]), "F_adult": (F_adult, ["Topp", "Trosa"]), "M_adult": (M_adult, ["Trunks"]), "F_elder": (F_elder, ["Topp", "Trosa"]), "M_elder": (M_elder, ["Trunks"])}
UNDER = {"F_teen": (0, 1), "M_teen": (0, 1)}              # base parts under the new garment, (top, shorts): 0 long, 1 short
EXTRA = {"M_teen": [M_teen_jeans]}                       # more pieces of the same outfit


def wire(f, o, mask, base, new=None, more=()):
    """Plagg = 1 wears the new garment over the figure's own base layer; 0 gives back the switches the file had before."""
    a = f.arm; a["Plagg"] = 1; a.id_properties_ui("Plagg").update(min=0, max=1, description="1 nytt plagg, 0 som tidigare")

    def var(d):
        if "p" not in [v.name for v in d.variables]: v = d.variables.new(); v.name = "p"; v.type = "SINGLE_PROP"; v.targets[0].id = a; v.targets[0].data_path = '["Plagg"]'
    keep = [f.id + "_" + b for b in base if b not in ("Topp", "Drakt")]; two = {}
    if "Drakt" in base: two = {f.id + "_Linne": "0", f.id + "_Innershorts": "0"}          # the suit in two parts
    if new:                                               # the thigh skin goes with every new garment
        for path in ("hide_render", "hide_viewport"): d = new["hud"].driver_add(path).driver; d.type = "SCRIPTED"; var(d); d.expression = "not p"
    if new and "topp" in new:
        for k, n, d_ in (("Undertopp", 0, "topp"), ("Undershorts", 1, "shorts")): a[k] = UNDER[f.id][n]; a.id_properties_ui(k).update(min=0, max=1, description="Med Plagg = 1: 0 lång, 1 kort " + d_)
        two = {f.id + "_Linne": "s > 0", f.id + "_Innershorts": "s > 0"}; prop = {f.id + "_Linne": "Undertopp", f.id + "_Innershorts": "Undershorts", new["topp"].name: "Undertopp", new["shorts"].name: "Undershorts"}

        def choice(d, name): v = d.variables.new(); v.name = "s"; v.type = "SINGLE_PROP"; v.targets[0].id = a; v.targets[0].data_path = '["%s"]' % prop[name]
        for c in (new["topp"], new["shorts"]):
            for path in ("hide_render", "hide_viewport"): d = c.driver_add(path).driver; d.type = "SCRIPTED"; var(d); choice(d, c.name); d.expression = "not p or s <= 0"
    for c in bpy.data.collections[f.id + "_Klader"].objects:
        if c is o or not c.animation_data or (new and c in new.values()): continue
        for fc in c.animation_data.drivers:
            d = fc.driver; var(d)
            if c.name in two:
                if "topp" in new: choice(d, c.name)
                d.expression = "(p and %s) or (not p and (%s))" % (two[c.name], d.expression)
            else: d.expression = ("not p and (%s)" if c.name in keep else "p or (%s)") % d.expression
    if f.body.animation_data:
        for fc in f.body.animation_data.drivers: d = fc.driver; var(d); d.expression = "not p and (%s)" % d.expression
    for t, paths, e in [x for a_, b_ in [(o, mask), *more] for x in ((a_, ("hide_render", "hide_viewport"), "not p"), (b_, ("show_render", "show_viewport"), "p"))]:
        for path in paths: d = t.driver_add(path).driver; d.type = "SCRIPTED"; var(d); d.expression = e
    a.update_tag()


def shoot(cam, path, c, width, res, yaw):
    sc = bpy.context.scene; a = math.radians(yaw); d = Vector((math.sin(a), -math.cos(a), .06)).normalized(); cam.location = Vector(c) + d * 8; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler(); cam.data.ortho_scale = width; sc.render.resolution_x, sc.render.resolution_y = res; sc.render.filepath = path; bpy.ops.render.render(write_still=True)


def main():
    only = A.get("only", ",".join(PLAN)).split(","); sc = bpy.context.scene; bpy.context.view_layer.update(); done = []; extra = []
    for fid in only:
        if fid in ansikte.YOUNG: ansikte.clean(fid)
        profil.fix(fid)
        fn, base = PLAN[fid]; f = Figure(fid, base); e = f.body.evaluated_get(bpy.context.evaluated_depsgraph_get()); ev = np.array([(e.matrix_world @ v.co)[:] for v in e.data.vertices]) - [f.arm.location.x, 0, 0]
        if len(ev) == len(f.skinV): print("POSE", fid, "largest error %.6f" % np.abs(ev - f.skinV).max())
        print("FIG", fid, "q %.2f waist %.3f crotch %.3f" % (f.q, f.waist, f.crotch), {k: round(float(v), 3) for k, v in f.neck.items()}); g = None; col = bpy.data.collections[fid + "_Klader"]; keep = {}
        cls = Garment.build

        def build(self, *a, **k): keep["g"] = self; return cls(self, *a, **k)
        Garment.build = build; o = fn(f, col); Garment.build = cls; g = keep["g"]; o["Referens"] = fn.__doc__; mask = g.cover(); more = []
        for fn2 in EXTRA.get(fid, []): Garment.build = build; o2 = fn2(f, col); Garment.build = cls; o2["Referens"] = fn2.__doc__; more.append((o2, keep["g"].cover("Dold_" + o2.name[len(fid) + 1:]))); extra.append((fid, f, o2)); print("BUILT", o2.name, len(o2.data.vertices), len(o2.data.polygons))
        wire(f, o, mask, base, underlag.split(f) if "Drakt" in base else None, more); print("BUILT", o.name, len(o.data.vertices), len(o.data.polygons)); done.append((fid, f, o))
        if fid in bad.FIGURES:
            for b in bad.sew(f, col, types.SimpleNamespace(**globals())): extra.append((fid, f, b)); print("BUILT", b.name, len(b.data.vertices), len(b.data.polygons))
    bpy.context.view_layer.update()
    for fid, f, o in done + extra:                        # how far the garment ends up from where it was drawn, and how much skin shows through it
        e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); V = np.array([(e.matrix_world @ v.co)[:] for v in e.data.vertices]) - [f.arm.location.x, 0, 0]; H, F, D = f.tree.near(V[: len(V)], .3); print("CHECK", o.name, "points inside the body", int((D < -.0015).sum()), "of", len(V), "deepest %.4f" % D.min(), "z", V[:, 2].min().round(3), V[:, 2].max().round(3))
    if "out" in A: bpy.ops.wm.save_as_mainfile(filepath=A["out"], compress=True, copy=True)
    if "shots" in A:
        cam = sc.camera; sc.render.engine = "CYCLES"; sc.cycles.samples = 48; sc.cycles.use_denoising = True; res = int(A.get("res", 900)); pr = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA"):
            try:
                pr.compute_device_type = kind; pr.get_devices()
                if any(d.type == kind for d in pr.devices):
                    for d in pr.devices: d.use = d.type == kind
                    sc.cycles.device = "GPU"; break
            except Exception as x: print("no", kind, x)
        for fid, f, o in done:
            for q in PLAN: bpy.data.collections[q].hide_render = q != fid
            h = f.tree.V[:, 2].max() + .02 if fid[2:] != "baby" else .56; x = f.arm.location.x
            for n, y in (("a", 0), ("b", 38), ("c", 180)): bpy.data.objects["Golv"].hide_render = y > 90; shoot(cam, os.path.join(A["shots"], "%s_%s.png" % (fid, n)), (x, 0, h / 2), h * 1.08, (int(res * .82), res), y)
    print("ALLDONE")


main()
