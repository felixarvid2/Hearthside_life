"""The head seen from the side: a nose with a rounded, slightly lifted tip instead of a hanging one, and modelled ears.

nose()  moves the ridge and tip in depth only, so the face keeps its look from the front; the wings stay
ears()  smooths the old flat ear into the head and sets a new one on it: rim, inner fold, bowl, tragus and lobe
New points have SpelVertex -1; no other point changes its number in the game's own mesh."""
import os, math
import bpy, bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import figures as FG, geometry as G, surface as S

BODIES = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../../authoring/characters/bodies")); _base = {}
YOUNG = ("baby", "child", "teen")
RINGS, SEG = [.2, .38, .52, .64, .74, .83, .91, .97, 1.0], 26
# tip: how far the nose stands out compared with before; bend: over 1 gives a hollow ridge; ear: share of the old ear's distance from the head
SHAPE = dict(baby=dict(tip=.90, bend=1.55, ear=.62, size=.90), child=dict(tip=.92, bend=1.45, ear=.62, size=.92), teen=dict(tip=.86, bend=1.22, ear=.72, size=.95), adult=dict(tip=.86, bend=1.10, ear=.74, size=.96), elder=dict(tip=.94, bend=1.0, ear=.74, size=1.04))


def step(a, b, x): t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def basis(body):
    """Rest positions of the game's own body, numbered as SpelVertex."""
    if body not in _base:
        with bpy.data.libraries.load(os.path.join(BODIES, body, "fitting.blend")) as (s, d): d.meshes = []; d.objects = ["Body"]
        o = d.objects[0]; _base[body] = G.coords(o.data, "Basis") if o.data.shape_keys else G.coords(o.data); bpy.data.objects.remove(o)
    return _base[body]


class Face:
    def __init__(self, fid):
        self.id = fid; self.o = bpy.data.objects[fid + "_Kropp"]; self.me = me = self.o.data; self.f = f = FG.FACES[fid]; self.body = FG.FIG[fid]["body"]; s = G.SRC[self.body]; self.u = f["s"] / f["hs"]; self.Z = lambda y: s["menton"] + (f["chin"] - y) * self.u; self.stage = fid[2:]; self.k = SHAPE[self.stage]
        self.slot = next(i for i, m in enumerate(me.materials) if "Skin" in m.name); me.uv_layers.active = me.uv_layers["UVMap"]; self.co = G.coords(me); sv = np.empty(len(self.co), np.int32); me.attributes["SpelVertex"].data.foreach_get("value", sv); self.base = basis(self.body)[sv]; self.skin = np.zeros(len(self.co), bool)
        for p in me.polygons:
            if p.material_index == self.slot: self.skin[list(p.vertices)] = True
        n = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get("vector", n); self.normals = n.reshape(-1, 3); self.lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", self.lv); self.moved = np.zeros(len(self.co), bool); self.soft = None

    def put(self, co): self.moved |= np.linalg.norm(co - self.co, axis=1) > 2e-5; self.co = co; self.me.vertices.foreach_set("co", co.ravel()); self.me.update()

    def finish(self):
        """Points that moved get their normals from the new shape, the others keep theirs."""
        me = self.me; n = np.zeros((len(me.loops), 3), np.float32); keep = ~self.moved[self.lv]; n[: len(self.lv)][keep] = self.normals[keep]
        if self.soft is not None: on, vn = self.soft; k = on[self.lv]; n[: len(self.lv)][k] = vn[self.lv][k]          # the folded points of the old ear are shaded as plain skin
        me.normals_split_custom_set(n.tolist()); me.update()


def picture(name):
    im = bpy.data.images[name]; n = im.size[0]; a = np.empty(n * n * 4, np.float32); im.pixels.foreach_get(a); return im, a.reshape(n, n, 4)


def store(im, a): im.pixels.foreach_set(a.ravel()); im.update(); im.pack()


def nose(h):
    co = h.co.copy(); f = h.f; zb = h.Z(f["nose"][1]) - .0035; zr = h.Z(f["eye"][1]) + .002; w = f["nose"][2] * h.u; x, y, z = co.T; mid = h.skin & (np.abs(x) < .0045) & (y < -.05)
    at = lambda q: y[mid & (np.abs(z - q) < .0045)].min(); yr = at(zr); low = mid & (z < zb + .001) & (z > zb - .010); yb = y[low].max() if low.any() else yr; yb = min(yb, yr + .002)
    flat = yb + (yr - yb) * np.clip((z - zb) / (zr - zb), 0, 1); p = flat - y; Q = np.linspace(zb, zr, 60); L = mid & (p > 0) & (z > zb - .002) & (z < zr + .004); o = np.argsort(z[L]); zz, pp = z[L][o], p[L][o]; env = np.array([pp[np.abs(zz - q) < .0030].max(initial=0) for q in Q]); g = env > 0; env = np.interp(Q, Q[g], env[g]); env = np.convolve(np.pad(env, 2, mode="edge"), np.ones(5) / 5, "valid")
    top = env.max() * h.k["tip"]; s = (Q - zb) / (zr - zb); st = .30; up = np.clip((s - st) / (1 - st), 0, 1); want = np.where(s > st, top * (1 - up) ** h.k["bend"], top * (.42 + .58 * np.sqrt(np.clip(1 - ((st - s) / st) ** 2, 0, 1))))
    peak = want.max()
    for _ in range(3): want = np.convolve(np.pad(want, 4, mode="edge"), np.ones(9) / 9, "valid")
    want *= peak / want.max(); ratio = np.clip(want / np.maximum(env, .0012), .35, 1.25); lat = step(.95 * w, .40 * w, np.abs(x)); hi = step(zr + .001, zr - .006, z) * step(zb - .003, zb + .002, z); r = 1 + (np.interp(z, Q, ratio) - 1) * lat * hi; m = h.skin & (p > 0) & (y < -.05) & (np.abs(x) < w * 1.2); co[m, 1] = (flat - p * r)[m]
    print("NOSE", h.id, "stood out %.1f mm, now %.1f; tip %.1f mm above the base, was %.1f" % (env.max() * 1e3, want.max() * 1e3, (Q[want.argmax()] - zb) * 1e3, (Q[env.argmax()] - zb) * 1e3)); h.put(co)


def nose_paint(h, P, N, M):
    """The nostrils drawn from the front had run out along the side of the nose."""
    im, a = picture(h.id + "_hud"); C = a[..., :3].astype(float); f = h.f; w = f["nose"][2] * h.u; zb = h.Z(f["nose"][1]); zt = h.Z(f["nose"][0]); ax = np.abs(P[..., 0]); z = P[..., 2]; y = P[..., 1]
    face = M & (y < -.06); cheek = face & (ax > w * 1.7) & (ax < w * 2.6) & (np.abs(z - zt) < .012); tone = np.median(C[cheek], 0); side = step(.30, .62, np.abs(N[..., 0])) * step(-.62, -.25, N[..., 2]); W = side * step(w * 1.35, w * 1.05, ax) * step(zb - .003, zb + .002, z) * step(zt + .013, zt - .003, z) * face; L = C.mean(2); dark = step(.97, .80, L / tone.mean()); under = step(zb + .0015, zb + .0050, z) * step(.22 * w, .36 * w, ax) * step(w * 1.2, w * .95, ax) * step(zt + .008, zt, z) * step(-.70, -.40, N[..., 2]) * face * step(.90, .70, L / tone.mean()) * .72; W = np.maximum(W * dark, under)[..., None]
    lift = tone * np.array([.985, .95, .94]); W = W * .8; C = C * (1 - W) + lift * W; a[..., :3] = np.clip(C, 0, 1); store(im, a)


# ---- the ear, in its own plane: q towards the back of the head, v up, both 1 at the outline ----
def width(v): return np.where(v > -2, .59 * (1 + .15 * np.clip(v, -1, 1)), 0)


def relief(q, v):
    """Height over the ear's plane, in half ear heights; and how deep in shade."""
    r = np.hypot(q, v); th = np.degrees(np.arctan2(v, q)); up = np.where(th < -120, th + 360, th); g = lambda x, s: np.exp(-(x / s) ** 2)
    rim = .16 * g(r - .90, .085) * step(-75, -35, up) * step(172, 135, up); roll = -.07 * np.clip((r - .91) / .09, 0, 1) ** 2 * step(-.85, -.45, q); fold = .12 * g(r - .56, .10) * step(-70, -35, up) * step(100, 55, up); d = np.hypot((q + .20) / .50, (v + .10) / .42); bowl = step(1.05, .45, d)
    h = rim + roll + fold - .24 * bowl + .20 * g(np.hypot(q + .80, (v + .13) * .9), .17) + .10 * g(np.hypot(q - .06, v + .52), .15) + .05 * g(np.hypot(q + .05, v + .80), .24); crus = g((v - .10 - .25 * (q + .75)), .07) * step(-.95, -.75, q) * step(-.15, -.40, q); h = h + .09 * crus
    shade = np.clip(.30 * bowl * (1 - .55 * crus) + .20 * g(r - .73, .07) * step(-55, -25, up) * step(175, 140, up) + .16 * g(np.hypot(q + .46, v + .12), .17), 0, .60); return h, shade, np.clip(rim / .16 + g(np.hypot(q + .05, v + .80), .3), 0, 1)


def room(M, w, h):
    """A free rectangle in the skin image."""
    n = len(M); F = np.pad(np.cumsum(np.cumsum(M.astype(np.int64), 0), 1), ((1, 0), (1, 0))); c = F[h:, w:] - F[:-h, w:] - F[h:, :-w] + F[:-h, :-w]; y, x = np.nonzero(c == 0); return (int(x[0]), int(y[0])) if len(x) else None


def harmonic(h, inside, val):
    """Values on the inner points become the smoothest ones that fit those around them."""
    i = np.nonzero(inside)[0]; ix = {int(v): k for k, v in enumerate(i)}; same = h.same; nb = {}
    for p in h.me.polygons:
        v = [int(same[a]) for a in p.vertices]
        for a in range(len(v)): nb.setdefault(v[a], set()).update((v[a - 1], v[(a + 1) % len(v)]))
    u = sorted({int(same[a]) for a in i}); ux = {v: k for k, v in enumerate(u)}; A = np.zeros((len(u), len(u))); B = np.zeros((len(u), val.shape[1]))
    for v in u:
        k = ux[v]; q = nb.get(v, ()); A[k, k] = max(len(q), 1)
        if not q: B[k] = val[v]
        for a in q:
            if a in ux: A[k, ux[a]] -= 1
            else: B[k] += val[a]
    X = np.linalg.solve(A + np.eye(len(u)) * 1e-9, B); out = val.copy()
    for a in i: out[a] = X[ux[int(same[a])]]
    return out


def ears(h, P, N, M):
    me = h.me; f = h.f; co = h.co.copy(); b0 = h.base; s = G.SRC[h.body]; h.key = co.copy(); lo, hi = (1.606, 1.697) if h.body == "ubc_female" else (1.645, 1.727)
    lat = np.abs(b0[:, 0]); by, bz = b0[:, 1], b0[:, 2]; old = h.skin & (lat > .052) & (by > -.012) & (by < .062) & (bz > lo) & (bz < hi) & ((by < .046) | (lat > .066)) & ((bz < hi - .012) | (lat > .0725)); old |= h.skin & (lat > .0735) & (bz > lo - .004) & (bz < hi + .004) & (by > -.008)
    key = {}; same = np.array([key.setdefault(tuple(np.round(p, 5)), j) for j, p in enumerate(b0)])                     # points that lie on each other move together, or a slit opens
    for _ in range(2):
        g = np.zeros(len(co), bool); np.logical_or.at(g, same, old); old = g[same] & h.skin; grow = old.copy()
        for p in me.polygons:
            v = list(p.vertices)
            if _ == 0 and old[v].any(): grow[v] = True
        old = grow & h.skin & (lat > .035)
    h.same = same
    im, a = picture(h.id + "_hud"); n = len(a); C = a[..., :3].astype(float); uv = np.empty(len(me.loops) * 2); me.uv_layers["UVMap"].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2); first = np.zeros(len(co), int); first[h.lv[::-1]] = np.arange(len(h.lv))[::-1]; px = np.clip((uv[first] * n).astype(int), 3, n - 4); val = np.median(np.stack([C[px[:, 1] + i, px[:, 0] + j] for i in (-3, 0, 3) for j in (-3, 0, 3)]), 0)
    z1, z0 = h.Z(f["ear"][1]), h.Z(f["ear"][2]); cz = (z0 + z1) / 2; b = (z1 - z0) / 2 * h.k["size"]; cy = .021; lean = .20; cl, sl = math.cos(lean), math.sin(lean); vn = harmonic(h, old, h.normals[first].astype(float)); h.soft = (old, vn / np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)); co = harmonic(h, old, co); W_ = np.zeros((len(co), len(h.o.vertex_groups)))
    for i, p in enumerate(me.vertices):
        for g in p.groups: W_[i, g.group] = g.weight
    W2 = harmonic(h, old, W_); W2[W2 < 1e-4] = 0; W2 /= np.maximum(W2.sum(1, keepdims=True), 1e-9)                         # and follow the bones as the skin around them does
    for i in np.nonzero(old)[0]:
        for g in np.nonzero((W_[i] > 0) | (W2[i] > 0))[0]:
            if W2[i, g] > 0: h.o.vertex_groups[int(g)].add([int(i)], float(W2[i, g]), "REPLACE")
            else: h.o.vertex_groups[int(g)].remove([int(i)])
    far = np.linalg.norm(co - h.key, axis=1) > .0012; g = np.zeros(len(co), bool); np.logical_or.at(g, h.same, far); gone = g[h.same] & old; val = harmonic(h, gone, val); T = [tuple(p.vertices) for p in me.polygons if p.material_index == h.slot]
    tree = BVHTree.FromPolygons([Vector(p) for p in co], T)

    def head(y, z, sx, tree=tree):
        r = tree.ray_cast(Vector((sx * .25, y, z)), Vector((-sx, 0, 0))); return abs(r[0].x) if r[0] is not None else f["half"][0] * h.u
    # the head gives way under the ear, or the bowl would be filled with cheek
    Y, Zz = co[:, 1] - cy, co[:, 2] - cz; e_v = (Zz * cl + Y * sl) / b; e_u = (Y * cl - Zz * sl) / b; e = np.hypot((e_u / width(e_v) + .16) / .62, (e_v + .10) / .52); sink = h.skin & (np.abs(co[:, 0]) > .04) & (e < 1); sunk = co.copy(); sunk[sink, 0] -= np.sign(co[sink, 0]) * (.34 * b * step(1.0, .55, e[sink]))
    h.put(sunk); low = BVHTree.FromPolygons([Vector(p) for p in sunk], T); out = f["half"][0] * h.u + (f["ear"][0] - f["half"][0]) * h.u * h.k["ear"]; W, Hh = int(round(210 * n / 2048)), int(round(300 * n / 2048)); busy = S.dilate(M[..., None].astype(np.float32), M, 1)[..., 0] > 0; busy = M.copy()
    for _ in range(7): busy = busy | np.roll(busy, 1, 0) | np.roll(busy, -1, 0) | np.roll(busy, 1, 1) | np.roll(busy, -1, 1)
    busy[:4] = busy[-4:] = True; busy[:, :4] = busy[:, -4:] = True; k = 1.0; at = None
    while at is None and k > .3: at = room(busy, int(W * k), int(Hh * k)); k *= .93 if at is None else 1
    if at is None: raise SystemExit("STOP: no room for the ear in the skin image of " + h.id)
    W, Hh = int(W * k), int(Hh * k); print("EAR", h.id, "old points", int(old.sum()), "height %.1f mm, stands out to %.1f (was %.1f), image room %d x %d at %s" % (2e3 * b, out * 1e3, np.abs(h.key[old, 0]).max() * 1e3, W, Hh, at))
    # the picture: the ear's own plane fills the rectangle, a plain strip beside it is for the back
    strip = int(W * .14); fw = W - strip; umax = .80; X_, Y_ = np.meshgrid(np.arange(W), np.arange(Hh)); v = (Y_ + .5) / Hh * 2.10 - 1.05; uu = (X_ + .5) / fw * 2 * umax - umax; q = uu / width(v); _, shade, warm = relief(q, v); near = M & (np.abs(P[..., 0]) > .045) & (P[..., 1] > -.045) & (P[..., 1] < .075) & (P[..., 2] > cz - .8 * b) & (P[..., 2] < cz + 1.1 * b); L = C.mean(2); tone = np.median(C[near & (L >= np.percentile(L[near], 45))], 0)
    pic = tone * (1 - shade[..., None] * np.array([.78, 1.0, 1.06])); pic = pic * (1 - .32 * warm[..., None]) + tone * np.array([1.05, .90, .87]) * .32 * warm[..., None]; pic[:, fw:] = tone * np.array([.97, .93, .92]); rows, cols = slice(at[1], at[1] + Hh), slice(at[0], at[0] + W)
    # old ear paint on the smoothed patch goes too
    O, _, _ = S.raster_attr(me, h.slot, n, np.c_[gone.astype(float), np.zeros(len(old)), np.zeros(len(old))]); paint, _, _ = S.raster_attr(me, h.slot, n, val); on = step(.0, .55, O[..., 0])[..., None] * M[..., None]; C = C * (1 - on) + paint * on; edge = ~M & (S.dilate(on.astype(np.float32), M, 5)[..., 0] > 0); C[edge] = S.dilate(C.astype(np.float32), M, 5)[edge]; C[rows, cols] = pic; a[..., :3] = np.clip(C, 0, 1); store(im, a)
    im2, a2 = picture(h.id + "_plan"); O, _, _ = S.raster_attr(me, h.slot, n, np.c_[old.astype(float), np.zeros(len(old)), np.zeros(len(old))]); on = step(.0, .55, O[..., 0])[..., None] * M[..., None]; a2[..., :3] = a2[..., :3] * (1 - on) + np.array([.5, .5, 1.0]) * on; edge = ~M & (S.dilate(on.astype(np.float32), M, 5)[..., 0] > 0); a2[..., :3][edge] = S.dilate(a2[..., :3].astype(np.float32), M, 5)[edge]; a2[rows, cols, :3] = (.5, .5, 1.0); store(im2, a2)
    # the shape
    th = np.arange(SEG) * 2 * math.pi / SEG; Q = np.concatenate([[(0.0, 0.0)]] + [np.stack([r * np.cos(th), r * np.sin(th)], 1) for r in RINGS]); q, v = Q.T; u = q * width(v); hgt, _, _ = relief(q, v); front = -width(v); bm = bmesh.new(); bm.from_mesh(me); dl = bm.verts.layers.deform.verify(); il = bm.verts.layers.int["SpelVertex"]; ul = bm.loops.layers.uv["UVMap"]; gi = h.o.vertex_groups["Head"].index
    for sx in (1, -1):
        place = lambda u_, v_: (cy + (u_ * cl + v_ * sl) * b, cz + (v_ * cl - u_ * sl) * b)
        hinge = np.array([np.mean([head(*place(-width(k_) * .85, k_ * .8), sx)]) for k_ in v]); hinge = np.polyval(np.polyfit(v, hinge, 1), v); by_ = place(width(.25), .25); x_h = np.polyval(np.polyfit(v, hinge, 1), .25); slope = (out - x_h) / (2 * width(.25) * b * .92); open_ = np.where(v < -.45, 1 - .38 * step(-.45, -1, v), 1.0); arm = np.clip(u - front, 0, None) * b * slope * open_; al = math.atan(slope)
        yy, zz = place(u, v); x = hinge + arm + hgt * b * math.cos(al); yy = yy - hgt * b * math.sin(al) * .8; surf = np.array([head(c, d, sx) for c, d in zip(yy, zz)]); fr = step(-.42, -.93, q); x = x * (1 - fr) + (surf - .0030 + hgt.clip(0) * b * .9) * fr
        ring = slice(1 + SEG * (len(RINGS) - 1), 1 + SEG * len(RINGS)); rq, rv = Q[ring].T; back = []                    # the back: a rounded edge, then in to the head
        for r, drop, blend in ((.955, .10, 0.0), (.80, .17, .35), (.55, .20, 1.0)):
            uq, vq = rq * r, rv * r; uu_ = uq * width(vq); y2, z2 = place(uu_, vq); hy = np.interp(vq, np.sort(v), hinge[np.argsort(v)]); x2 = hy + np.clip(uu_ + width(vq), 0, None) * b * slope * np.interp(vq, [-1, -.45], [.62, 1]) - drop * b; sf = np.array([min(head(c, d, sx), head(c, d, sx, low)) for c, d in zip(y2, z2)]) - .004; x2 = np.minimum(x2, x[ring]) * (1 - blend) + sf * blend; f2 = step(-.35, -.8, rq); x2 = x2 * (1 - f2) + np.minimum(x2, sf) * f2; back.append(np.stack([x2, y2, z2], 1))
        V = np.concatenate([np.stack([x, yy, zz], 1)] + back); V[:, 0] *= sx; bv = []
        for p in V: t = bm.verts.new(p); t[dl][gi] = 1.0; t[il] = -1; bv.append(t)
        rows_n = len(RINGS) + 3; id_ = lambda r, j: 0 if r < 0 else 1 + r * SEG + j % SEG; F = [(0, id_(0, j), id_(0, j + 1)) for j in range(SEG)]
        for r in range(rows_n - 1):
            for j in range(SEG): F += [(id_(r, j), id_(r + 1, j), id_(r + 1, j + 1)), (id_(r, j), id_(r + 1, j + 1), id_(r, j + 1))]
        for t in F:
            c = [V[i] for i in t]; isback = max(t) >= 1 + SEG * len(RINGS); t = t if sx > 0 else t[::-1]; fc = bm.faces.new([bv[i] for i in t]); fc.material_index = h.slot; fc.smooth = True
            for lp, i in zip(fc.loops, t):
                if isback: lp[ul].uv = ((at[0] + fw + strip * .55) / n, (at[1] + Hh * (.3 + .4 * ((i * 7) % 11) / 11)) / n)
                else: lp[ul].uv = ((at[0] + (u[i] + umax) / (2 * umax) * fw) / n, (at[1] + (v[i] + 1.05) / 2.10 * Hh) / n)
    nv = len(co); bm.to_mesh(me); bm.free(); me.update(); fn = np.array([p.normal[:] for p in me.polygons][-2 * len(F):]); mid = np.array([p.center[:] for p in me.polygons][-2 * len(F):]); print("EARS", h.id, "new points", len(me.vertices) - nv, "faces", 2 * len(F), "rim faces out %.2f" % (fn[:, 0] * np.sign(mid[:, 0]) > 0).mean())


RAW = {}                                                   # the planes of the whole body, also where the file has no skin, before the ears take room in the picture


def fix(fid):
    im = bpy.data.images[fid + "_plan"]; k = im.size[0]; b = np.empty(k * k * 4, np.float32); im.pixels.foreach_get(b); RAW[fid] = b.reshape(k, k, 4)[..., :3].copy()
    h = Face(fid); nose(h); P, N, M = S.raster(h.me, h.slot, bpy.data.images[fid + "_hud"].size[0])
    if h.stage in YOUNG: nose_paint(h, P, N, M)
    ears(h, P, N, M); h.finish()
