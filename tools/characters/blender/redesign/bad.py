"""Swimwear for children and teens. It is worn instead of the base suit, not over it: Plagg = 2 (and 3 where there is an alternative)
hides the base suit and shows a garment that covers everything the file has no skin for. The build stops if a hole is left.

F_child  2 swimsuit                    M_child  2 swim shirt and swim shorts
F_teen   2 swimsuit, 3 two-piece       M_teen   2 swim shorts, with skin on the upper body"""
import bpy, math
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree
import tailor as T, underlag as U
from tailor import Garment, smooth, unit, UP

OVER = .004                                               # a tight garment reaches this far over the edge of the skin


def line(f, P):
    """The leg opening of a swimsuit: just below the crotch on the inside, at its height on the outside."""
    x = f.J["thigh_l"][0]; return f.crotch + (-.036 + .046 * smooth(x - .01 * f.q, x + .07 * f.q, np.abs(P[:, 0]))) * f.q


class Suit:
    """The old one-piece suit in the pose: what a tight garment has to cover, and where its upper edge runs."""
    def __init__(self, f):
        d = bpy.data.objects[f.id + "_Drakt"]; self.f = f; self.V = U.posed(f, d); self.T = T.tris_of(d.data); self.tree = T.Tree(self.V, self.T); key = {}; w = np.array([key.setdefault(tuple(np.round(v.co, 5)), i) for i, v in enumerate(d.data.vertices)]); self.weld = w[self.T]; E = np.sort(np.concatenate([self.weld[:, [0, 1]], self.weld[:, [1, 2]], self.weld[:, [2, 0]]]), 1); u, n = np.unique(E, axis=0, return_counts=True); e = u[(n == 1) & (u[:, 0] != u[:, 1])]; e = e[self.V[e].mean(1)[:, 2] > f.waist]
        S = np.concatenate([self.V[e[:, 0]] * (1 - t) + self.V[e[:, 1]] * t for t in np.linspace(0, 1, 6)]); self.rim = KDTree(len(S)); [self.rim.insert(p, i) for i, p in enumerate(S)]; self.rim.balance()
        S = U.edges_of_skin(f); mid = S[(S[:, 2] > f.crotch + .03 * f.q) & (S[:, 2] < f.waist + .02 * f.q) & (np.abs(S[:, 0]) < f.J["upperarm_l"][0])]; up = S[(S[:, 2] > f.waist + .02 * f.q) & (S[:, 2] < f.neck["z"] - .12 * f.q)]; self.low, self.high = mid[:, 2].max(), up[:, 2].min(); print("SUIT", f.id, "crotch %.3f waist %.3f neck %.3f, belly skin %.3f to %.3f" % (f.crotch, f.waist, f.neck["z"], self.low, self.high))

    def welded(self):
        """The suit as one connected surface."""
        used, inv = np.unique(self.weld, return_inverse=True); F = inv.reshape(-1, 3); return self.V[used], F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]

    def rimmed(self, V): return np.array([self.rim.find(p)[2] < .003 for p in V.tolist()], float)

    def edge(self, P):
        """Metres inside the suit's upper edge (negative outside), and nowhere but close to the suit."""
        H, F, _ = self.tree.near(P); r = np.array([self.rim.find(h)[2] for h in H.tolist()]); off = np.linalg.norm(P - H, axis=1); return np.minimum(np.where(r > .002, r + OVER, OVER - np.sqrt(np.maximum(off ** 2 - .0064 ** 2, 0))), .022 - off)


def tight(O, s, below=None, above=None, legs=True):
    """A pattern for elastic cloth that lies on the body; below/above cut it at a height."""
    f = s.f; k = lambda e: (lambda x: np.full(np.shape(x), e))

    class Swim(O.Cut):
        def cut(self, P):
            c = s.edge(P); c = np.minimum(c, (P[:, 2] - line(f, P)) * .9) if legs else c
            if below is not None: c = np.minimum(c, below - P[:, 2])
            return c if above is None else np.minimum(c, P[:, 2] - above)
    return Swim(f, k(.0048), k(.0048), k(.0048), hang=False, slit=.004)


def piping(g, part, r):
    """An elastic edge along every opening."""
    for L in g.loops:
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[L, L[:1]], axis=0), axis=1))]; n = max(16, int(d[-1] / (.013 * max(g.q, .6)))); C = np.stack([np.interp(np.linspace(0, d[-1], n, endpoint=False), d, np.r_[L[:, k], L[:1, k]]) for k in range(3)], 1)
        for _ in range(2): C = C * .5 + (np.roll(C, 1, 0) + np.roll(C, -1, 0)) * .25
        H, F, _ = g.f.tree.near(C); N = unit((g.f.tree.N[g.f.tree.T[F]] * g.f.tree.bary(H, F)[..., None]).sum(1))
        for _ in range(3): N = unit(N * .5 + (np.roll(N, 1, 0) + np.roll(N, -1, 0)) * .25)
        g.tube(C + N * .0008, part, r * .55, r, 6, True, N)


def sew_tight(O, s, col, name, colors, faces, paint=None, deco=None, tone=.035, **k):
    f = s.f; g = Garment(f, name, colors); c = tight(O, s, **k); g.src = (s.tree, U.weights(f, bpy.data.objects[f.id + "_Drakt"])); V, F = s.welded(); V = T.relax(V + T.normals(V, F) * .0012, F, 2, hold=s.rimmed(V)); g.cloth(c.field, c.cut, None, 0, faces, gap=.0045, surf=(V, F)); piping(g, "kant", .0062 * f.q)
    if deco: deco(g)
    o = g.build(col, paint, 1024, tone=tone); return o, g, c.cut


def shorts(O, s, col, colors, top, end, paint, ease=.010):
    """Loose swim shorts with a lining in the same colour, so that nothing is open from below."""
    f = s.f; q = f.q; g = Garment(f, "Badshorts", colors); lerp = O.lerp; c = O.Cut(f, lerp((0, .024), (.5, ease + .006), (1, ease)), lerp((0, .02), (2, .02)), lerp((0, .024), (.4, .032), (1, .040)), leg_end=end, top=top); g.cloth(c.field, c.cut, O.box(f, x=.42, lo=f.crotch - .42 * q, hi=top + .05 * q), .0058, 1200, .006, gap=.007)
    lin = lambda P: np.minimum(top - .010 * q - P[:, 2], P[:, 2] - f.crotch + .050 * q); V, F = s.welded(); V, F = T.clip(V, F, lin(V)); V, F = T.decimate(V, F, 900); g.add(V, F, "foder")
    y = O.girth(f, top)[2]; g.band((0, y, top), UP, -.030 * q, .002 * q, "linning", .0045 * q, 0, .27, 40, .0014 * q, src=g.trunk)
    fr = g.front(0, top - .014 * q); fr["o"] = fr["o"] + fr["out"] * .005 * q
    for sx in (-1, 1): g.strip(fr, [(sx * .004 * q, 0), (sx * .013 * q, -.030 * q), (sx * .016 * q, -.066 * q)], .0065 * q, "snore", .007 * q)
    g.puff(fr, [(x * q, z * q) for x, z in [(-.011, -.007), (.011, -.007), (.013, 0), (.011, .007), (-.011, .007), (-.013, 0)]], "snore", .007 * q, .006 * q, .004)
    o = g.build(col, paint, 1024); return o, g, lin


def check(f, s, name, skins, cuts, trees):
    """Where the file has no skin there must be cloth."""
    n = np.empty(len(s.V) * 3); d = bpy.data.objects[f.id + "_Drakt"]; d.data.attributes["lyft"].data.foreach_get("vector", n); n = n.reshape(-1, 3); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); C = f.pose(T.coords(d.data) - n * .004, U.weights(f, d))[s.T].mean(1); have = np.zeros(len(C), bool)
    for V, F in [(f.skinV, U.skin_faces(f))] + [(U.posed(f, o), T.tris_of(o.data)) for o in skins]: _, k, D = T.Tree(V, F).near(C, .02); have |= (k >= 0) & (np.abs(D) < .0012)
    cloth = np.zeros(len(C), bool)
    for c, t in zip(cuts, trees): _, k, D = t.near(C, .05); cloth |= (c(C + s.tree.N[s.T].mean(1) * .006) > .002) & (k >= 0) & (D < .004)
    bad = int((~have & ~cloth).sum()); print("COVER", f.id, name, "open points", bad, "of", len(C), "| skin", int(have.sum()), "cloth", int(cloth.sum()))
    k = ~have & ~cloth
    if bad: print("HOLE", [(np.round(c(C[k][:8] + s.tree.N[s.T].mean(1)[k][:8] * .006), 4).tolist(), np.round(t.near(C[k][:8], .05)[2], 4).tolist()) for c, t in zip(cuts, trees)])
    if bad: raise SystemExit("STOP: %s leaves a hole on %s: %s" % (name, f.id, np.round(C[~have & ~cloth][:6], 3).tolist()))


def wire(f, sets, legs):
    """Plagg = 2, 3: the swimwear and its skin, and nothing else of the wardrobe."""
    a = f.arm; top = max(sets); names = ", ".join("%d %s" % (k, v[0]) for k, v in sets.items()); a.id_properties_ui("Plagg").update(min=0, max=top, description="0 som tidigare, 1 nytt plagg, " + names); mine = {o for v in sets.values() for o in v[1]}

    def var(d):
        if "p" not in [v.name for v in d.variables]: v = d.variables.new(); v.name = "p"; v.type = "SINGLE_PROP"; v.targets[0].id = a; v.targets[0].data_path = '["Plagg"]'

    def put(d, e):
        if len(e) > 250: raise SystemExit("STOP: rule too long: " + e)
        var(d); d.expression = e
    swim = {m for v in sets.values() for m in v[2]}
    for c in bpy.data.collections[f.id + "_Klader"].objects:
        if c in mine or (legs and c.name == f.id + "_Larhud"): continue
        if not c.animation_data: raise SystemExit("STOP: no rule on " + c.name)
        for fc in c.animation_data.drivers: put(fc.driver, "p > 1 or (%s)" % fc.driver.expression)
    for fc in f.body.animation_data.drivers: put(fc.driver, "p < 2 and (%s)" % fc.driver.expression)
    for k, (_, objs, masks) in sets.items():
        for o in objs:
            for path in ("hide_render", "hide_viewport"): d = o.driver_add(path).driver; d.type = "SCRIPTED"; put(d, "p != %d" % k)
        for m in masks:
            for path in ("show_render", "show_viewport"): d = m.driver_add(path).driver; d.type = "SCRIPTED"; put(d, "p == %d" % k)
    a.update_tag()


# ---- the garments ----
def sew(f, col, O):
    q = f.q; s = Suit(f); r = np.random.default_rng(6); WHITE = (.95, .92, .86); keepref = lambda o, t: o.__setitem__("Referens", t)
    if f.id[0] == "F":
        hud = U.skin(f, "Badhud", lambda P: line(f, P) + .024 * q - P[:, 2])
        if f.id == "F_child":
            def deco(g):
                for p, n in g.scatter(.052 * q, seed=4): g.stamp(p, n, r.choice([.011, .015]) * q, T.polygon(O.STAR), r.choice([0, 1]) and WHITE or (.98, .78, .30), r.uniform(-.5, .5))
            o, g, c = sew_tight(O, s, col, "Baddrakt", dict(tyg=(.86, .33, .30), kant=WHITE), 1900, None, deco); keepref(o, "Swimsuit with stars"); m = g.cover("Dold_Bad"); check(f, s, "swimsuit", [hud], [c], [g.tree]); wire(f, {2: ("baddräkt", [o, hud], [m])}, False); return [o]

        zs = np.linspace(f.crotch, f.neck["z"], 16); trunk = s.V[np.abs(s.V[:, 0]) < f.J["upperarm_l"][0] * .95]; near = [trunk[np.abs(trunk[:, 2] - z) < .03 * q, 1] for z in zs]; ymid = np.array([(v.min() + v.max()) / 2 for v in near]); ymid = np.convolve(np.pad(ymid, 2, mode="edge"), np.ones(5) / 5, "valid")

        def sides(P, N, pt, C):
            m = (pt == 0) & (np.abs(P[:, 1] - np.interp(P[:, 2], zs, ymid)) < .024 * q) & (np.abs(P[:, 0]) > .05 * q); C[m] = (.13, .52, .56); return C
        o, g, c = sew_tight(O, s, col, "Baddrakt", dict(tyg=(.15, .19, .34), kant=(.13, .52, .56)), 2100, sides); keepref(o, "Sports swimsuit"); m = g.cover("Dold_Bad"); check(f, s, "swimsuit", [hud], [c], [g.tree])
        up, low = s.high - .014 * q, s.low + .042 * q; hud2 = hud.copy(); hud2.name = f.id + "_Badhud_2"; hud2.animation_data_clear(); col.objects.link(hud2)

        def bands(z0, z1):
            def paint(P, N, pt, C): k = (pt == 0) & (P[:, 2] > z0) & (P[:, 2] < z1); C[k] = WHITE; k = (pt == 0) & (P[:, 2] > z0 - .022 * q) & (P[:, 2] < z0 - .010 * q); C[k] = WHITE; return C
            return paint
        K = dict(tyg=(.10, .50, .55), kant=(.15, .19, .34)); o1, g1, c1 = sew_tight(O, s, col, "Badtopp", K, 1200, bands(up + .045 * q, up + .058 * q), above=up, legs=False); keepref(o1, "Sports swim top"); m1 = g1.cover("Dold_Badtopp"); o2, g2, c2 = sew_tight(O, s, col, "Badunderdel", K, 1000, bands(low - .040 * q, low - .027 * q), below=low); keepref(o2, "Swim bottoms, high waist"); m2 = g2.cover("Dold_Badunderdel")
        check(f, s, "two-piece", [hud2], [c1, c2], [g1.tree, g2.tree]); wire(f, {2: ("baddräkt", [o, hud], [m]), 3: ("tvådelad", [o1, o2, hud2], [m1, m2])}, False); return [o, o1, o2]
    top = s.low + .020 * q; lar = bpy.data.objects[f.id + "_Larhud"]
    if f.id == "M_teen":
        def wave(P, N, pt, C):
            z = P[:, 2] - f.crotch + .055 * q - .010 * q * np.sin(np.arctan2(P[:, 0], -P[:, 1]) * 14); m = (pt == 0) & (z < 0); C[m] = (.93, .52, .20); m = (pt == 0) & (z >= 0) & (z < .010 * q); C[m] = WHITE; return C
        o, g, lin = shorts(O, s, col, dict(tyg=(.14, .22, .40), linning=(.12, .19, .35), foder=(.12, .19, .35), snore=WHITE), top, .66, wave, .003); keepref(o, "Swim shorts"); m = g.cover("Dold_Bad"); hud = U.skin(f, "Overkropp", lambda P: P[:, 2] - top + .034 * q); check(f, s, "swim shorts", [hud, lar], [lin], [T.Tree(s.V, s.T)]); wire(f, {2: ("badshorts", [o, hud], [m])}, True); return [o]
    fish = [(-.050, -.004), (-.030, -.020), (0, -.026), (.028, -.016), (.040, -.004), (.062, -.024), (.056, 0), (.062, .024), (.040, .006), (.028, .018), (0, .026), (-.030, .018)]

    def deco(g):
        fr = g.front(0, f.neck["z"] - .200 * q); g.patch(fr, [(x * q, y * q) for x, y in fish], "vit", .005 * q, .012); eye = fr["o"] + fr["u"] * -.032 * q + fr["v"] * .004 * q; g.stamp(eye, fr["out"], .005 * q, T.disc(.9), (.14, .20, .32), part=2)
    o, g, c = sew_tight(O, s, col, "Badtroja", dict(tyg=(.20, .50, .66), kant=(.94, .55, .20), vit=WHITE), 1500, None, deco, above=f.crotch + .045 * q, legs=False); keepref(o, "Swim shirt"); m = g.cover("Dold_Badtroja")

    def stripe(P, N, pt, C):
        _, t = O.outer(f, P, 2); k, _ = O.outer(f, P, 2); m = (pt == 0) & (k > .93); C[m] = WHITE; return C
    hud = U.skin(f, "Badhud", lambda P: f.crotch - .032 * q - P[:, 2]); o2, g2, lin = shorts(O, s, col, dict(tyg=(.94, .55, .20), linning=(.88, .49, .17), foder=(.88, .49, .17), snore=WHITE), top, .68, stripe, .016); keepref(o2, "Swim shorts"); m2 = g2.cover("Dold_Bad"); check(f, s, "swim shirt and shorts", [hud], [c, lin], [g.tree, T.Tree(s.V, s.T)]); wire(f, {2: ("badtröja och badshorts", [o, o2, hud], [m, m2])}, False); return [o, o2]


FIGURES = ("F_child", "F_teen", "M_child", "M_teen")
