"""Cuts new garments around the finished, posed figures: a loose surface from a distance field, low-poly planes, modelled details and a painted texture.
Everything is built in the pose the figure stands in (metres, soles at z = 0) and then carried back to the rig's rest pose with the figure's own weights."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

UP = np.array([0, 0, 1.0])


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def unit(v):
    v = np.asarray(v, float); return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def smin(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b * (1 - h) + a * h - k * h * (1 - h)


def coords(me):
    a = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", a); return a.reshape(-1, 3)


def tris_of(me, ok=lambda p: True):
    out = []
    for p in me.polygons:
        if ok(p):
            v = list(p.vertices); out += [(v[0], v[i], v[i + 1]) for i in range(1, len(v) - 1)]
    return np.array(out, int).reshape(-1, 3)


def normals(V, T):
    """Vertex normals, shared between points in the same place."""
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); _, w = np.unique(np.round(V, 5), axis=0, return_inverse=True); w = w.ravel()
    A = np.zeros((w.max() + 1, 3))
    for k in range(3): np.add.at(A, w[T[:, k]], n)
    return unit(A)[w]


def relax(V, T, n, lam=.5, hold=None):
    E = np.unique(np.sort(np.r_[T[:, :2], T[:, 1:], T[:, [2, 0]]], axis=1), axis=0); c = np.zeros(len(V)); np.add.at(c, E.ravel(), 1); V = V.copy()
    for _ in range(n):
        A = np.zeros_like(V); np.add.at(A, E[:, 0], V[E[:, 1]]); np.add.at(A, E[:, 1], V[E[:, 0]]); d = (A / np.maximum(c, 1)[:, None] - V) * lam
        V += d if hold is None else d * (1 - hold)[:, None]
    return V


class Tree:
    """A surface that can be asked for its nearest point or hit by a ray."""
    def __init__(self, V, T):
        self.V, self.T, self.N = V, T, normals(V, T); self.b = BVHTree.FromPolygons([Vector(v) for v in V], [tuple(int(i) for i in t) for t in T])

    def bary(self, H, f):
        a, b, c = (self.V[self.T[f, k]] for k in range(3)); v0, v1, v2 = b - a, c - a, H - a; d = lambda x, y: (x * y).sum(-1)
        d00, d01, d11, d20, d21 = d(v0, v0), d(v0, v1), d(v1, v1), d(v2, v0), d(v2, v1); q = np.maximum(d00 * d11 - d01 * d01, 1e-18); v = (d11 * d20 - d01 * d21) / q; w = (d00 * d21 - d01 * d20) / q
        B = np.clip(np.stack([1 - v - w, v, w], -1), 0, 1); return B / B.sum(-1, keepdims=True)

    def near(self, P, far=9.0):
        """hit point, face (-1: none), signed distance"""
        H = np.zeros((len(P), 3)); F = np.full(len(P), -1); q = self.b.find_nearest
        for i, p in enumerate(P.tolist()):
            h = q(p, far)
            if h[0] is not None: H[i] = h[0]; F[i] = h[2]
        ok = F >= 0; D = np.full(len(P), far); B = self.bary(H[ok], F[ok]); n = (self.N[self.T[F[ok]]] * B[..., None]).sum(1); v = P[ok] - H[ok]; D[ok] = np.linalg.norm(v, axis=1) * np.where((v * n).sum(1) < 0, -1, 1)
        return H, F, D

    def ray(self, o, d, far=9.0):
        h = self.b.ray_cast(Vector(o), Vector(d), far); return (np.array(h[0]), np.array(h[1])) if h[0] is not None else (None, None)


class Figure:
    def __init__(self, fid, base):
        self.id = fid; a = self.arm = bpy.data.objects[fid + "_Rigg"]; self.body = bpy.data.objects[fid + "_Kropp"]; self.z0 = a.location.z; self.bones = [b.name for b in a.data.bones]; ix = {n: i for i, n in enumerate(self.bones)}
        self.M = np.array([np.array(a.pose.bones[n].matrix @ a.data.bones[n].matrix_local.inverted()) for n in self.bones]); Vs, Ts, Ws, n = [], [], [], 0
        for name in [fid + "_Kropp"] + [fid + "_" + b for b in base]:
            o = bpy.data.objects[name]; me = o.data; W = np.zeros((len(me.vertices), len(self.bones))); gi = [ix.get(g.name, -1) for g in o.vertex_groups]
            for v in me.vertices:
                for g in v.groups:
                    if gi[g.group] >= 0: W[v.index, gi[g.group]] = g.weight
            W /= np.maximum(W.sum(1, keepdims=True), 1e-9); V = self.pose(coords(me), W); keep = [i for i, m in enumerate(me.materials) if "Skin" in m.name or "Tyg" in m.name]; T = tris_of(me, lambda p: p.material_index in keep)
            if name == fid + "_Kropp": self.skinV = V; self.isskin = np.zeros(len(V), bool); self.isskin[T.ravel()] = True
            Vs.append(V); Ts.append(T + n); Ws.append(W); n += len(V)
        self.W = np.concatenate(Ws); self.tree = Tree(np.concatenate(Vs), np.concatenate(Ts)); g = lambda *k: sum(self.W[:, i] for i, b in enumerate(self.bones) if b.startswith(k))
        hand = ("hand", "index", "middle", "ring", "pinky", "thumb"); L = [b for b in self.bones if b.endswith("_l")]; R = [b for b in self.bones if b.endswith("_r")]; pick = lambda side, k: self.W[:, [ix[b] for b in side if b.startswith(k)]].sum(1)
        ak = ("upperarm", "lowerarm") + hand; lk = ("thigh", "calf", "foot", "ball"); self.reg = np.stack([pick(L, ak), pick(R, ak), pick(L, lk), pick(R, lk)], 1); self.arms = Tree(self.tree.V, self.tree.T[(self.reg[:, :2].sum(1)[self.tree.T] > .9).all(1)]); self.core = Tree(self.tree.V, self.tree.T[(self.reg[:, :2].sum(1)[self.tree.T] < .2).all(1)]); self.headw = g("Head"); self.footw = g("foot", "ball")
        P = lambda b: np.array(a.pose.bones[b].head) + [0, 0, self.z0]; self.J = {b: P(b) for b in self.bones}; self.chain = [[self.J[b + s] for b in c] for s, c in (("_l", ("upperarm", "lowerarm", "hand")), ("_r", ("upperarm", "lowerarm", "hand")), ("_l", ("thigh", "calf", "foot")), ("_r", ("thigh", "calf", "foot")))]
        self.roll = []                                    # each limb as a smooth tube: middle and radius along it, so that sleeves and legs hang straight instead of showing muscles
        for k, (side, keys) in enumerate(((L, ("upperarm", "lowerarm")), (R, ("upperarm", "lowerarm")), (L, ("thigh", "calf")), (R, ("thigh", "calf")))):
            m = pick(side, keys) > .75; V = self.tree.V[m]; t, ax, _ = self.along(V, k); e = V - ax; g_ = np.arange(.15, 2.0, .1); mid, rad = [], []
            for x in g_:
                w = np.abs(t - x) < .09
                if w.sum() < 6: mid.append(mid[-1] if mid else np.zeros(3)); rad.append(rad[-1] if rad else .03); continue
                c_ = (e[w].min(0) + e[w].max(0)) / 2; mid.append(c_); rad.append(np.percentile(np.linalg.norm(e[w] - c_, axis=1), 88))
            mid, rad = np.array(mid), np.array(rad)
            for _ in range(5): mid[1:-1] = (mid[:-2] + 2 * mid[1:-1] + mid[2:]) / 4; rad[1:-1] = (rad[:-2] + 2 * rad[1:-1] + rad[2:]) / 4
            self.roll.append((g_, mid, rad))
        self.q = (self.J["neck_01"][2] - self.J["pelvis"][2]) / .55; V = self.tree.V; zn = self.J["neck_01"][2]; m = (np.abs(V[:, 2] - zn - .012 * self.q) < .012 * self.q) & (np.abs(V[:, 0]) < .1 * self.q + .02) & (self.reg.sum(1) < .2); r = V[m]
        self.neck = dict(z=zn, y=(r[:, 1].min() + r[:, 1].max()) / 2, ry=np.ptp(r[:, 1]) / 2, rx=np.abs(r[:, 0]).max()); m = (np.abs(V[:, 0]) < .012 * self.q) & (V[:, 2] > self.J["calf_l"][2]) & (V[:, 2] < self.J["pelvis"][2] + .02); self.crotch = V[m, 2].min() if m.any() else self.J["pelvis"][2] - .05; self.waist = self.J["spine_01"][2] * .35 + self.J["spine_02"][2] * .65

    def pose(self, P, W, back=False):
        M = np.einsum("vb,bij->vij", W, self.M)
        if back: P = P - [0, 0, self.z0]; return np.linalg.solve(M[:, :3, :3], (P - M[:, :3, 3])[..., None])[..., 0]
        return np.einsum("vij,vj->vi", M[:, :3, :3], P) + M[:, :3, 3] + [0, 0, self.z0]

    def along(self, P, k):
        """Position on limb k (0/1 arms, 2/3 legs): 0 at the first joint, 1 at the middle one, 2 at the last; metres past an end; nearest point of the axis"""
        a, b, c = self.chain[k]; l1, l2 = np.linalg.norm(b - a), np.linalg.norm(c - b); u, v = (b - a) / l1, (c - b) / l2; s = (P - a) @ u; t = (P - b) @ v; s1 = np.clip(s, 0, l1); t1 = np.maximum(t, 0)
        d1 = np.linalg.norm(P - a - s1[:, None] * u, axis=1); d2 = np.linalg.norm(P - b - t1[:, None] * v, axis=1); first = d1 < d2
        return np.where(first, np.minimum(s, l1) / l1, 1 + t1 / l2), np.where(first[:, None], a + s1[:, None] * u, b + t1[:, None] * v), np.where(first[:, None], u, v)

    def tube(self, P, k, ease, end, cap):
        """Distance to limb k as a loose tube with the given ease."""
        t, ax, _ = self.along(P, k); g, mid, rad = self.roll[k]; c = ax + np.stack([np.interp(t, g, mid[:, i]) for i in range(3)], 1); r = (np.interp(t, g, rad) + ease(t) * self.q) * (.45 + .55 * smooth(-.05, .30, t)); a, b, e = self.chain[k]; L = np.where(t < 1, np.linalg.norm(b - a), np.linalg.norm(e - b)); return np.maximum(np.linalg.norm(P - c, axis=1) - r, (t - end) * L - cap)

    def at(self, k, t):
        a, b, c = self.chain[k]; return (a + (b - a) * t, unit(b - a)) if t < 1 else (b + (c - b) * (t - 1), unit(c - b))


def nets(F, o, h):
    """Naive surface nets; inside is negative."""
    s = F < 0; c = np.zeros(np.array(F.shape) - 1, int); P = np.zeros((*c.shape, 3)); K = np.zeros(c.shape); X, Y, Z = c.shape; sl = lambda d: tuple(slice(d[i], d[i] + c.shape[i]) for i in range(3)); cube = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    for a in cube:
        for ax in range(3):
            if a[ax]: continue
            b = tuple(a[i] + (i == ax) for i in range(3)); fa, fb = F[sl(a)], F[sl(b)]; x = (fa < 0) != (fb < 0); t = np.where(x, fa / np.where(x, fa - fb, 1), 0); K += x
            for i in range(3): P[..., i] += x * (a[i] + (t if i == ax else 0))
    on = K > 0; idx = np.full(c.shape, -1); idx[on] = np.arange(on.sum()); V = (P[on] / K[on][:, None] + np.argwhere(on)) * h + o; Q = []
    for ax in range(3):
        u, v = (ax + 1) % 3, (ax + 2) % 3; lo = [slice(None)] * 3; hi = [slice(None)] * 3; lo[ax] = slice(0, -1); hi[ax] = slice(1, None); a, b = s[tuple(lo)], s[tuple(hi)]; w = np.argwhere(a != b)
        w = w[(w[:, u] > 0) & (w[:, v] > 0) & (w[:, u] < F.shape[u] - 1) & (w[:, v] < F.shape[v] - 1)]; e = np.eye(3, dtype=int); g = lambda d: idx[tuple((w - d).T)]
        q = np.stack([g(e[u] + e[v]), g(e[v]), g(0 * e[u]), g(e[u])], 1); f = a[tuple(w.T)]; Q.append(np.where(f[:, None], q, q[:, ::-1]))
    Q = np.concatenate(Q); return V, np.r_[Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]]


def solid(F, h):
    """Everything the outside air cannot reach through a gap wider than two cells counts as inside."""
    free = F > h; air = np.zeros(F.shape, bool)
    for ax in range(3):
        for e in (0, -1): i = [slice(None)] * 3; i[ax] = e; air[tuple(i)] = free[tuple(i)]
    n = 0
    while air.sum() != n:
        n = air.sum()
        for ax in range(3):
            for _ in range(4):
                a = [slice(None)] * 3; b = [slice(None)] * 3; a[ax] = slice(1, None); b[ax] = slice(0, -1); up = air.copy(); up[tuple(a)] |= air[tuple(b)]; up[tuple(b)] |= air[tuple(a)]; air = up & free
    near = air.copy()
    for ax in range(3):
        for _ in range(2): a = [slice(None)] * 3; b = [slice(None)] * 3; a[ax] = slice(1, None); b[ax] = slice(0, -1); up = near.copy(); up[tuple(a)] |= near[tuple(b)]; up[tuple(b)] |= near[tuple(a)]; near = up
    return np.where(near, F, np.minimum(F, -h * .5))


def refine(V, T, cut, size):
    """Smaller triangles, in the same planes, where an opening is going to be cut."""
    for _ in range(3):
        c = np.abs(cut(V)); bm = bmesh.new(); vs = [bm.verts.new(v) for v in V]
        for t in T:
            try: bm.faces.new([vs[i] for i in t])
            except ValueError: pass
        bm.verts.index_update(); E = [e for e in bm.edges if e.calc_length() > size and min(c[e.verts[0].index], c[e.verts[1].index]) < e.calc_length()]
        if E: bmesh.ops.subdivide_edges(bm, edges=E, cuts=1); bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.verts.index_update(); V = np.array([v.co[:] for v in bm.verts]); T = np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free()
        if not E: break
    return V, T


def biggest(V, T, share=.08):
    par = np.arange(len(V))
    while True:
        m = np.minimum(np.minimum(par[T[:, 0]], par[T[:, 1]]), par[T[:, 2]]); new = par.copy()
        for k in range(3): np.minimum.at(new, T[:, k], m)
        new = new[new]
        if (new == par).all(): break
        par = new
    lab = par[T[:, 0]]; u, n = np.unique(lab, return_counts=True); T = T[np.isin(lab, u[n >= share * n.max()])]; used = np.unique(T); re = np.full(len(V), -1); re[used] = np.arange(len(used)); return V[used], re[T]


def decimate(V, T, n):
    me = bpy.data.meshes.new("t"); me.from_pydata(V.tolist(), [], T.tolist()); o = bpy.data.objects.new("t", me); bpy.context.scene.collection.objects.link(o); d = o.modifiers.new("d", "DECIMATE"); d.ratio = min(1, n / len(T)); bpy.context.view_layer.update()
    e = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); V, T = coords(e), tris_of(e); bpy.data.objects.remove(o); bpy.data.meshes.remove(me); bpy.data.meshes.remove(e); return V, T


def clip(V, T, c):
    """Keeps the part of the surface where c > 0, with a clean new edge."""
    c = np.where(np.abs(c) < 1e-5, 1e-5, c); V = V.tolist(); out = []; mid = {}

    def cut(i, j):
        k = (min(i, j), max(i, j))
        if k not in mid: t = c[i] / (c[i] - c[j]); V.append([V[i][q] + (V[j][q] - V[i][q]) * t for q in range(3)]); mid[k] = len(V) - 1
        return mid[k]
    for t in T.tolist():
        s = [c[i] > 0 for i in t]
        if all(s): out.append(t)
        elif any(s):
            p = []
            for a in range(3):
                i, j = t[a], t[(a + 1) % 3]
                if s[a]: p.append(i)
                if s[a] != s[(a + 1) % 3]: p.append(cut(i, j))
            out += [[p[0], p[k], p[k + 1]] for k in range(1, len(p) - 1)]
    V, T = np.array(V), np.array(out); bm = bmesh.new(); vs = [bm.verts.new(v) for v in V]                 # short slivers at the new edge go
    for t in T:
        try: bm.faces.new([vs[i] for i in t])
        except ValueError: pass
    bmesh.ops.dissolve_degenerate(bm, dist=.0025, edges=bm.edges); bmesh.ops.triangulate(bm, faces=bm.faces); loose = [v for v in bm.verts if not v.link_faces]; bmesh.ops.delete(bm, geom=loose, context="VERTS"); bm.verts.index_update()
    V = np.array([v.co[:] for v in bm.verts]); T = np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free(); return V, T


def rims(T):
    """Boundary loops as ordered point lists."""
    e = {}
    for t in T.tolist():
        for a in range(3): e[(t[a], t[(a + 1) % 3])] = 1
    nxt = {i: j for i, j in e if (j, i) not in e}; out = []
    while nxt:
        s, j = nxt.popitem(); L = [s]
        while j != s and j in nxt: L.append(j); j = nxt.pop(j)
        out.append(L)
    return out


class Garment:
    """Collects cloth and details; part 0 is the cloth itself, the others have one colour each."""
    def __init__(self, fig, name, colors):
        self.f, self.name = fig, name; self.names = list(colors); self.rgb = np.array([colors[k] for k in self.names], float); self.V, self.T, self.part, self.rigid, self.n = [], [], [], [], 0; self.q = fig.q; self.stamps = []; self.belts = []; self.edges = []; self.sk = None; self.src = None

    def add(self, V, T, part, rigid=False):
        V = np.asarray(V, float); T = np.asarray(T, int); self.V.append(V); self.T.append(T + self.n); self.part.append(np.full(len(T), self.names.index(part))); self.rigid.append(np.full(len(V), len(self.V) if rigid else 0)); self.n += len(V)

    # ---- cloth ----
    def cloth(self, field, cut, box, h, faces, noise=.004, iters=9, gap=.006, seed=1, fill=False, surf=None):
        f = self.f; V, T = surf if surf is not None else self.grown(field, box, h, noise, iters, seed, fill); V = self.outside(V, gap); V, T = decimate(V, T, faces); V = self.outside(V, gap); V[:, 2] = np.maximum(V[:, 2], .0015); V, T = refine(V, T, cut, .022 * max(self.q, .6)); V, T = clip(V, T, cut(V)); self.cutf = cut; s = self.hanging(V, T)
        if len(s): t, L = cut.__self__.limb(V[s], 0); c = np.ones(len(V)); c[s] = np.minimum(1, (cut.__self__.arm_end - t) * L + 1e-5); V, T = clip(V, T, c)      # the sleeve ends straight there too
        V, T = biggest(V, T)
        self.tree = Tree(V, T); self.cutf = cut; self.fieldf = field; self.add(V, T, self.names[0]); self.loops = [V[L] for L in rims(T) if len(L) > 8]; Nn = self.tree.N; Hh, Ff, _ = f.tree.near(V); arm = f_arm(f, Ff, f.tree.bary(Hh, Ff)); m = (arm[T] < .5).all(1); self.trunk = Tree(V, T[m]); self.sleeve = [Tree(V, T[s]) if s.any() else self.tree for s in [(arm[T] > .5).all(1) & (V[T][:, :, 0].mean(1) * d > 0) for d in (1, -1)]]
        for L in [l for l in rims(T) if len(l) > 2]:                                 # the edge has thickness
            a = V[L]; b = a - Nn[L] * .005 * max(self.q, .6); m = len(L); self.edges.append((self.n, np.asarray(L))); self.add(np.r_[a, b], [t for i in range(m) for j in [(i + 1) % m] for t in ((j, i, m + i), (j, m + i, m + j))], self.names[0])
        print("CLOTH", self.f.id, self.name, "faces", len(T), "loops", [(len(L), np.round(L.mean(0), 2).tolist()) for L in self.loops])

    def grown(self, field, box, h, noise, iters, seed, fill):
        """The surface of a distance field around the figure."""
        f = self.f; lo, hi = np.array(box, float); n = np.ceil((hi - lo) / h).astype(int) + 1; ax = [lo[i] + np.arange(n[i]) * h for i in range(3)]; G = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3); far = .13 * max(self.q, .6) + .02
        H, F, D = f.tree.near(G, far); ok = F >= 0; D = self.checked(G, F, D); info = dict(P=G, D=D, H=H, reg=np.zeros((len(G), 4)))
        B = f.tree.bary(H[ok], F[ok]); info["reg"][ok] = (f.reg[f.tree.T[F[ok]]] * B[..., None]).sum(1); info["ok"] = ok; hd = np.zeros(len(G)); hd[ok] = (f.headw[f.tree.T[F[ok]]] * B).sum(1); v = np.maximum(field(info), (hd - .25) * .25); rng = np.random.default_rng(seed)
        if noise:
            for _ in range(7): k = unit(rng.normal(size=3)) * rng.uniform(16, 42) / max(self.q, .5); v = v + noise * self.q / 4.5 * np.sin(G @ k + rng.uniform(0, 6.3))
        V, T = nets(solid(v.reshape(n), h) if fill else v.reshape(n), lo, h); print("GRID", f.id, n.tolist(), "surface", len(T)); V, T = biggest(V, T, 1.0); return relax(V, T, iters), T

    def hanging(self, V, T):
        """Points of the sleeves that hang at waist height: there a sleeve is a piece of its own, however near the hip it is."""
        n = len(V); low = V[:, 2] < self.f.waist + .08 * self.q; par = np.arange(n); E = T[low[T].all(1)]; E = np.r_[E[:, :2], E[:, 1:]]
        while len(E):
            m = np.minimum(par[E[:, 0]], par[E[:, 1]]); new = par.copy(); np.minimum.at(new, E[:, 0], m); np.minimum.at(new, E[:, 1], m)
            if (new == par).all(): break
            par = new
        ids, cnt = np.unique(par[low], return_counts=True)
        s = np.zeros(n, bool)
        for i in ids:
            m = low & (par == i)
            if i != ids[cnt.argmax()] and np.abs(V[m, 0]).mean() > self.cutf.__self__.aw: s |= m
        return np.nonzero(s)[0]

    def checked(self, G, F, D):
        """Between toes the nearest normal can call open air inside; there rays decide instead."""
        f = self.f; k = np.nonzero((F >= 0) & (D < 0))[0]; k = k[f.footw[f.tree.T[F[k]]].max(1) > .1]; dirs = unit(np.array([(1, .1, .2), (-1, .2, .1), (.1, 1, .3), (.2, -1, .2), (.1, .2, 1), (.2, .1, -1), (.6, -.7, .5)], float)); D = D.copy()
        for i in k:
            n = 0
            for d in dirs: h, m = f.tree.ray(G[i], d); n += h is not None and m @ d > 0
            if n < 4: D[i] = -D[i]
        print("SIGN", f.id, "checked", len(k), "turned", int((D[k] > 0).sum())); return D

    def outside(self, V, gap):
        H, F, D = self.f.tree.near(V, .08); low = (F >= 0) & (D < gap); low[low] &= self.f.footw[self.f.tree.T[F[low]]].max(1) < .3; n = np.zeros_like(V); B = self.f.tree.bary(H[low], F[low]); n[low] = unit((self.f.tree.N[self.f.tree.T[F[low]]] * B[..., None]).sum(1)); V = V.copy(); V[low] = H[low] + n[low] * gap; return V

    # ---- details ----
    def frame(self, p, out, up=UP):
        """A flat drawing board in front of the garment: origin on the cloth, u to the viewer's right, v up."""
        out = unit(out); h, n = self.tree.ray(np.asarray(p) + out * .35, -out, .6)
        if h is None: h = np.asarray(p, float)
        u = unit(np.cross(up, out)); return dict(o=h, out=out, u=u, v=np.cross(out, u))

    def front(self, x, z, back=False): return self.frame((x, 0, z), (0, 1 if back else -1, 0))

    def normal_frame(self, fr, tilt=1.0):
        h, n = self.tree.ray(fr["o"] + fr["out"] * .2, -fr["out"], .5); n = fr["out"] if n is None else unit(n * np.sign(n @ fr["out"]) * tilt + fr["out"] * (1 - tilt) + 1e-9); u = unit(np.cross(fr["v"], n)); return dict(o=fr["o"], out=n, u=u, v=np.cross(n, u))

    def mesh2d(self, poly, step):
        P = np.asarray(poly, float); d = np.linalg.norm(np.roll(P, -1, 0) - P, axis=1); pts = []
        for i in range(len(P)):
            k = max(1, int(np.ceil(d[i] / step - .3))); pts += [P[i] + (P[(i + 1) % len(P)] - P[i]) * j / k for j in range(k)]
        pts = np.array(pts); m = len(pts); lo, hi = pts.min(0), pts.max(0); g = np.stack(np.meshgrid(np.arange(lo[0] + step / 2, hi[0], step), np.arange(lo[1] + step / 2, hi[1], step)), -1).reshape(-1, 2)
        a, b = pts, np.roll(pts, -1, 0); ins = np.zeros(len(g), bool); dist = np.full(len(g), 9.0)
        for p, r in zip(a, b):
            c = (p[1] > g[:, 1]) != (r[1] > g[:, 1]); x = p[0] + (g[:, 1] - p[1]) / (r[1] - p[1] + 1e-15) * (r[0] - p[0]); ins ^= c & (g[:, 0] < x); e = r - p; t = np.clip(((g - p) @ e) / (e @ e + 1e-15), 0, 1); dist = np.minimum(dist, np.linalg.norm(g - p - t[:, None] * e, axis=1))
        g = g[ins & (dist > step * .45)]; allp = np.r_[pts, g]; r = delaunay_2d_cdt([Vector(p) for p in allp], [], [list(range(m))], 1, 1e-7); V = np.array([v[:] for v in r[0]]); T = [t for t in r[2]]; T = np.array([(t[0], t[i], t[i + 1]) for t in T for i in range(1, len(t) - 1)])
        a1, b1 = V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]; s = a1[:, 0] * b1[:, 1] - a1[:, 1] * b1[:, 0]; T[s < 0] = T[s < 0][:, ::-1]; e = np.full(len(V), 9.0)
        for p, q in zip(a, b): w = q - p; t = np.clip(((V - p) @ w) / (w @ w + 1e-15), 0, 1); e = np.minimum(e, np.linalg.norm(V - p - t[:, None] * w, axis=1))
        return V, T, e

    def patch(self, fr, poly, part, lift=.005, step=.016, edge=.45, rigid=False):
        """A piece of cloth sewn on: follows the surface underneath, with a visible edge."""
        V, T, e = self.mesh2d(poly, step * max(self.q, .5)); W = []; last = 0
        for a, b in V:
            p = fr["o"] + fr["u"] * a + fr["v"] * b; h, _ = self.tree.ray(p + fr["out"] * .12, -fr["out"], .32); s = last if h is None else (h - p) @ fr["out"]; last = s; W.append(p + fr["out"] * s)
        W = np.array(W); k = np.where(e < 1e-5, edge, 1.0); top = W + fr["out"] * (lift * k)[:, None]; self.add(*self.shell(top, W - fr["out"] * .004, T), part, rigid); return top

    def shell(self, top, bottom, T):
        L = rims(T); n = len(top); S = [t for l in L for i in range(len(l)) for a, b in [(l[i], l[(i + 1) % len(l)])] for t in ((b, a, n + a), (b, n + a, n + b))]; return np.r_[top, bottom], np.r_[T, np.array(S, int)]

    def puff(self, fr, poly, part, depth=.01, soft=.01, lift=.0, step=.014, bend=None, rigid=True):
        """A free piece with soft edges: bows, buckles, petals."""
        V, T, e = self.mesh2d(poly, step * max(self.q, .5)); z = lift + depth * np.sqrt(np.clip(e / soft, 0, 1)) + (0 if bend is None else bend(V)); base = fr["o"] + fr["u"] * V[:, :1] + fr["v"] * V[:, 1:]; b = lift - .003 + (0 if bend is None else bend(V)); self.add(*self.shell(base + fr["out"] * z[:, None], base + fr["out"] * np.broadcast_to(b, len(V))[:, None], T), part, rigid)

    def strip(self, fr, path, width, part, lift=.004, step=.014):
        p = np.asarray(path, float); d = unit(np.gradient(p, axis=0)); n = np.stack([-d[:, 1], d[:, 0]], 1) * width / 2; return self.patch(fr, np.r_[p - n, (p + n)[::-1]], part, lift, step, .8)

    def button(self, fr, r, part, depth=.005, sides=10):
        a = np.arange(sides) * 2 * math.pi / sides; self.puff(self.normal_frame(fr), np.stack([np.cos(a), np.sin(a)], 1) * r, part, depth, r * .5, .001, 1.0)

    def buckle(self, fr, w, h, t, part, lift=.004):
        for poly in ([(-w, -h), (w, -h), (w, -h + t), (-w, -h + t)], [(-w, h - t), (w, h - t), (w, h), (-w, h)], [(-w, -h), (-w + t, -h), (-w + t, h), (-w, h)], [(w - t, -h), (w, -h), (w, h), (w - t, h)], [(-t * .3, -h), (t * .3, -h), (t * .3, h), (-t * .3, h)]): self.puff(fr, poly, part, .006, .004, lift, .03)

    def band(self, o, ax, s0, s1, part, thick=.006, lift=.0, far=.2, n=28, ribs=0, src=None, flare=0.0, rows=2, ref=None, even=2):
        """A cuff, belt or hem band around an axis, resting on what is underneath."""
        o = np.asarray(o, float); ax = unit(ax); u = unit(np.cross(ax, ref if ref is not None else (0, 1, 0))); v = np.cross(ax, u); src = src or self.tree; a = np.arange(n) * 2 * math.pi / n; D = np.cos(a)[:, None] * u + np.sin(a)[:, None] * v; S = np.linspace(s0, s1, rows); R = np.full((rows, n), np.nan)
        for i, s in enumerate(S):
            for j in range(n):
                h, _ = src.ray(o + ax * s + D[j] * far, -D[j], far)
                if h is not None: R[i, j] = (h - o - ax * s) @ D[j]
        for i in range(rows): g = np.isfinite(R[i]); R[i] = np.interp(np.arange(n), np.nonzero(g)[0], R[i][g], period=n) if g.any() else .05
        R = np.maximum(R, np.nanmax(R, axis=0) * .6)
        for _ in range(even): R = np.maximum(R, (np.roll(R, 1, 1) + np.roll(R, -1, 1)) / 2)
        rb = (np.arange(n) % 2) * ribs; k = np.linspace(0, 1, rows); prof = [(S[0], R[0] - .004)] + [(S[i], R[i] + lift + thick * (1 if 0 < i < rows - 1 else .85) - rb + flare * k[i]) for i in range(rows)] + [(S[-1], R[-1] - .004 + flare * .7)]
        V = np.concatenate([o + ax * s + D * np.asarray(r)[:, None] for s, r in prof]); T = [t for i in range(len(prof) - 1) for j in range(n) for a_, b_, c_, d_ in [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j)] for t in ((a_, b_, c_), (a_, c_, d_))]; self.add(V, T, part)
        if src is self.trunk: self.belts.append((self.n - len(V), self.n))
        return R

    def neckloop(self, n=48):
        """The neck opening, from the middle of the front towards the figure's left."""
        L = max(self.loops, key=lambda l: l[:, 2].mean() - 3 * abs(l[:, 0].mean())); N_ = np.roll(L, -1, 0); x = np.nonzero((L[:, 0] < 0) != (N_[:, 0] < 0))[0]; w = L[x, 0] / (L[x, 0] - N_[x, 0]); at = L[x] + (N_[x] - L[x]) * w[:, None]; j = int(np.argmin(at[:, 1])); L = np.r_[at[j:j + 1], np.roll(L, -(x[j] + 1), 0)]
        if L[len(L) // 4, 0] < 0: L = np.roll(L[::-1], 1, 0)
        C = np.r_[L, L[:1]]; s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; t = np.linspace(0, s[-1], n, endpoint=False); C = np.stack([np.interp(t, s, C[:, k]) for k in range(3)], 1)
        for _ in range(2): C = C * .5 + (np.roll(C, 1, 0) + np.roll(C, -1, 0)) * .25
        return C

    def collar(self, part, width, stand=.0, lift=.007, n=48, ends=None, steps=6, down=.35, flip=.006, C=None, close=False):
        """A turned-down collar: stands up from the neck opening, folds over and lies on the shoulders. width(s) with s from 0 to 1 around the neck."""
        C = self.neckloop(n) if C is None else C; n = len(C); c = np.array([0, C[:, 1].mean(), C[:, 2].mean()]); rows = []; s = np.arange(n) / n; w = np.array([width(x) for x in s]); O = (C - c) * [1, 1, 0]; O = unit(O); st = np.array([stand(x) for x in s]) if callable(stand) else np.full(n, stand)
        rows.append(C - O * .002 - UP * .004); rows.append(C + UP * st[:, None] - O * .001); rows.append(C + UP * st[:, None] * .97 + O * flip); P = C + O * .002; dirs = unit(O - UP * down)
        for k in range(steps):
            q = P + dirs * (w / steps)[:, None]; H, F, _ = self.tree.near(q, .3); nn = unit(self.tree.N[self.tree.T[F]].mean(1)); dirs = unit(dirs - nn * (dirs * nn).sum(1, keepdims=True)); P = H; fall = st * max(0, 1 - (k + 1) / 2.2); rows.append(P + nn * lift + UP * fall[:, None])
        rows.append(P + nn * .001); m = len(rows); V = np.concatenate(rows); i0, i1 = ends or (0, n); T = []
        for r in range(m - 1):
            for j in range(i0, i1 if not close else n):
                j2 = (j + 1) % n
                if not close and j + 1 >= i1: continue
                a, b, d, e = r * n + j, r * n + j2, (r + 1) * n + j2, (r + 1) * n + j; T += [(a, d, b), (a, e, d)]
        self.add(V, T, part); return rows

    def tube(self, C, part, ra, rb, n=8, closed=True, out=None):
        """A soft roll along a curve; ra outwards, rb upwards, per point."""
        C = np.asarray(C, float); m = len(C); ra, rb = np.broadcast_to(ra, m), np.broadcast_to(rb, m); t = unit(np.roll(C, -1, 0) - np.roll(C, 1, 0)) if closed else unit(np.gradient(C, axis=0)); o = unit(np.cross(t, UP)) if out is None else unit(out - t * (out * t).sum(1, keepdims=True)); u = np.cross(o, t); a = np.arange(n) * 2 * math.pi / n
        V = np.concatenate([C + o * (np.cos(x) * ra)[:, None] + u * (np.sin(x) * rb)[:, None] for x in a]); T = []
        for i in range(n):
            for j in range(m if closed else m - 1): A, B, D, E = i * m + j, i * m + (j + 1) % m, ((i + 1) % n) * m + (j + 1) % m, ((i + 1) % n) * m + j; T += [(A, B, D), (A, D, E)]
        if not closed: T += [(0, ((i + 1) % n) * m, i * m) for i in range(1, n - 1)] + [(m - 1, i * m + m - 1, ((i + 1) % n) * m + m - 1) for i in range(1, n - 1)]
        c = V.reshape(n, m, 3).mean(0); T = np.array(T); g = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); mid = V[T].mean(1) - c[(T % m)[:, 0]]
        if ((g * mid).sum(1) < 0).mean() > .5: T = T[:, ::-1]
        self.add(V, T, part)

    # ---- paint ----
    def scatter(self, dist, n=4000, seed=3, keep=None):
        """Evenly spread places on the cloth, each with its own upright frame."""
        V, T = self.tree.V, self.tree.T; A = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1); rng = np.random.default_rng(seed); f = rng.choice(len(T), n, p=A / A.sum()); r = rng.random((n, 2)); r[r.sum(1) > 1] = 1 - r[r.sum(1) > 1]; P = V[T[f, 0]] + (V[T[f, 1]] - V[T[f, 0]]) * r[:, :1] + (V[T[f, 2]] - V[T[f, 0]]) * r[:, 1:]; N = unit(self.tree.N[T[f]].mean(1)); out = []
        for p, q in zip(P, N):
            if (keep is None or keep(p)) and all(np.linalg.norm(p - o[0]) > dist for o in out): out.append((p, q))
        return out

    def stamp(self, p, n, size, shape, rgb, turn=0.0, up=UP, part=0): self.stamps.append((np.asarray(p, float), unit(n), size, shape, np.asarray(rgb, float), turn, np.asarray(up, float), part))

    # ---- finish ----
    def build(self, col, paint=None, size=2048, skirt=None, tone=.045, seed=2):
        f = self.f; V = np.concatenate(self.V); T = np.concatenate(self.T); part = np.concatenate(self.part); rigid = np.concatenate(self.rigid); A = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1); ok = A > 1e-10; T, part = T[ok], part[ok]
        H, F, _ = f.tree.near(V); B = f.tree.bary(H, F); W = (f.W[f.tree.T[F]] * B[..., None]).sum(1)
        if self.src: t_, w_ = self.src; h, k, _ = t_.near(V); W = (w_[t_.T[k]] * t_.bary(h, k)[..., None]).sum(1)      # a tight garment follows the base suit, also where an arm is near
        s = self.hanging(self.V[0], self.T[0])
        if len(s): h, k, _ = f.arms.near(V[s]); W[s] = (f.W[f.arms.T[k]] * f.arms.bary(h, k)[..., None]).sum(1)
        for a, b in self.belts: h, k, _ = f.core.near(V[a:b]); W[a:b] = (f.W[f.core.T[k]] * f.core.bary(h, k)[..., None]).sum(1)      # a belt follows the body even where an arm is nearer
        W[W < .02] = 0; W /= W.sum(1, keepdims=True); ix = {b: i for i, b in enumerate(f.bones)}
        self.sk = skirt
        if skirt:                                         # a skirt hangs from the hips and is taken along by each leg, more the further down it is
            zw, zh = skirt; u = smooth(zw + .02, zw - .10 * self.q, V[:, 2]) * (f_arm(f, F, B) < .3); u[s] = 0; zk, za = f.J["calf_l"][2], f.J["foot_l"][2]; k = np.clip((zw - V[:, 2]) / (zw - zk) * 1.25, 0, 1) * .92; c = np.clip((zk + .06 * self.q - V[:, 2]) / (.55 * (zk - za)), 0, 1) * .9
            if zh > zk: k = np.clip((zw - V[:, 2]) / (zw - zh), 0, 1) * .6; c = c * 0
            r = smooth(-.09 * self.q, .09 * self.q, V[:, 0]); S = np.zeros_like(W); S[:, ix["pelvis"]] = 1 - k; S[:, ix["thigh_l"]] = k * r * (1 - c); S[:, ix["thigh_r"]] = k * (1 - r) * (1 - c); S[:, ix["calf_l"]] = k * r * c; S[:, ix["calf_r"]] = k * (1 - r) * c; W = W * (1 - u)[:, None] + S * u[:, None]
        for n, L in self.edges: W[n:n + len(L)] = W[L]; W[n + len(L):n + 2 * len(L)] = W[L]
        for r in np.unique(rigid[rigid > 0]): m = rigid == r; W[m] = W[m].mean(0)
        me = bpy.data.meshes.new(f.id + "_" + self.name); me.from_pydata(V.tolist(), [], T.tolist()); o = bpy.data.objects.new(me.name, me); col.objects.link(o); vl = bpy.context.view_layer
        for q in bpy.context.selected_objects: q.select_set(False)
        o.select_set(True); vl.objects.active = o; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=.0025, area_weight=.3); bpy.ops.object.mode_set(mode="OBJECT")
        img = self.paint(me, V, T, part, paint, size, tone, seed); m = bpy.data.materials.new("Plagg_%s_%s" % (f.id, self.name)); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .85; b.inputs["Specular IOR Level"].default_value = .22; t = nt.nodes.new("ShaderNodeTexImage"); t.image = img; t.location = (-360, 200); nt.links.new(t.outputs[0], b.inputs["Base Color"]); m.diffuse_color = (*(self.rgb[0] ** 2.2), 1); me.materials.append(m)
        me.vertices.foreach_set("co", f.pose(V, W, True).ravel()); me.update(); me.shade_flat()
        for i, n in enumerate(f.bones):
            w = np.nonzero(W[:, i] > 1e-4)[0]
            if len(w):
                g = o.vertex_groups.new(name=n)
                for v in w: g.add([int(v)], float(W[v, i]), "REPLACE")
        o.parent = f.arm; a = o.modifiers.new("Armature", "ARMATURE"); a.object = f.arm; self.obj = o; return o

    def paint(self, me, V, T, part, fn, size, tone, seed):
        uv = np.empty(len(me.loops) * 2); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 3, 2) * size - .5; P = np.zeros((size, size, 3), np.float32); I = np.full((size, size), -1, np.int32); FN = unit(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]))
        for k in range(len(T)):
            t = uv[k]; x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0); x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 2, size); d = (t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (t[1, 1] - t[0, 1])
            if abs(d) < 1e-9 or x1 <= x0 or y1 <= y0: continue
            X, Y = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1)); a = ((t[1, 0] - X) * (t[2, 1] - Y) - (t[2, 0] - X) * (t[1, 1] - Y)) / d; b = ((t[2, 0] - X) * (t[0, 1] - Y) - (t[0, 0] - X) * (t[2, 1] - Y)) / d; c = 1 - a - b; e = 1.5 / math.sqrt(abs(d) + 1); m = (a > -e) & (b > -e) & (c > -e) & ((I[Y, X] < 0) | ((a >= 0) & (b >= 0) & (c >= 0)))
            P[Y[m], X[m]] = np.stack([a[m], b[m], c[m]], 1) @ V[T[k]]; I[Y[m], X[m]] = k
        ys, xs = np.nonzero(I >= 0); p = P[ys, xs].astype(float); k = I[ys, xs]; pt = part[k]; N = FN[k]; C = self.rgb[pt].copy()
        if fn: C = fn(p, N, pt, C)
        for q, n, s, shape, rgb, turn, up, on in self.stamps:
            m = np.nonzero((np.abs(p - q).max(1) < s * 1.6) & (N @ n > .15) & (pt == on))[0]
            if len(m): u = unit(np.cross(up, n)); v = np.cross(n, u); d = p[m] - q; a, b = d @ u / s, d @ v / s; c, z = math.cos(turn), math.sin(turn); al = np.clip(shape(a * c + b * z, b * c - a * z) * s / .0012 + .5, 0, 1)[:, None] * (np.abs(d @ n) < s)[:, None]; C[m] = C[m] * (1 - al) + rgb * al
        r = np.random.default_rng(seed); C *= (1 + tone * (((np.sin(np.round(FN, 2) @ [127.1, 311.7, 74.7]) * 43758.5453) % 1)[k] - .5) * 2 * np.where(pt == 0, 1, .4))[:, None]; C *= (1 + .025 * np.sin(p @ [2100, 300, 900]) * np.sin(p @ [-400, 1900, 1700]))[:, None]
        img = np.zeros((size, size, 3), np.float32) + self.rgb[0]; img[ys, xs] = C; M = I >= 0
        for _ in range(6):
            for ax, s in ((0, 1), (0, -1), (1, 1), (1, -1)): g = np.roll(M, s, ax) & ~M; img[g] = np.roll(img, s, ax)[g]; M |= g
        i = bpy.data.images.new(me.name, size, size, alpha=False); i.pixels.foreach_set(np.dstack([np.clip(img, 0, 1), np.ones((size, size), np.float32)]).astype(np.float32).ravel()); i.pack(); return i

    def cover(self, rule_name="Dold_Plagg"):
        """The figure's skin under the garment is masked, with a border left at every opening."""
        f = self.f; P = f.skinV; H, F, D = self.tree.near(P, .12 * max(self.q, .6) + .1); c = self.cutf(P); inside = (F >= 0) & (D < .007 * self.q) & (c > .040 * max(self.q, .5)) & f.isskin & (f.headw[: len(P)] < .15) & (P[:, 2] < f.neck["z"] + .03 * self.q) & (P[:, 2] > (f.crotch if self.sk else -1)); idx = [int(i) for i in np.nonzero(inside)[0]]; b = f.body; old = b.vertex_groups.get(rule_name)
        if old: b.vertex_groups.remove(old)
        g = b.vertex_groups.new(name=rule_name); g.add(idx, 1.0, "REPLACE"); m = b.modifiers.new(rule_name, "MASK"); m.vertex_group = g.name; m.invert_vertex_group = True; b.modifiers.move(len(b.modifiers) - 1, 0); return m


def f_arm(f, F, B): return (f.reg[f.tree.T[F]][..., :2].sum(-1) * B).sum(1)


# ---- shapes for stamps: signed, positive inside, about one unit wide ----
def disc(r=1.0, cx=0.0, cy=0.0, sx=1.0): return lambda u, v: r - np.hypot((u - cx) / sx, v - cy)


def moon(u, v): return np.minimum(1 - np.hypot(u, v), np.hypot(u - .48, v - .22) - .82)


def star(u, v, k=.45):
    a = (np.arctan2(u, v) + math.pi / 5) % (2 * math.pi / 5) - math.pi / 5; r = np.hypot(u, v); x, y = r * np.cos(a), np.abs(r * np.sin(a)); p, q = np.array([1.0, 0]), k * np.array([math.cos(math.pi / 5), math.sin(math.pi / 5)]); e = q - p; n = np.array([e[1], -e[0]]) / np.hypot(*e); return -((x - p[0]) * n[0] + (y - p[1]) * n[1]) * np.sign(-(-p @ n))


def leaf(l=1.0, w=.4, cx=0.0, cy=0.0, a=0.0):
    c, s = math.cos(a), math.sin(a)

    def f(u, v):
        x, y = (u - cx) * c + (v - cy) * s, (v - cy) * c - (u - cx) * s; return w * np.clip(1 - (x / l) ** 2, 0, 1) ** .9 - np.abs(y) - (np.abs(x) > l)
    return f


def line(pts, w):
    pts = np.array(pts, float)

    def f(u, v):
        d = np.full(np.shape(u), 9.0)
        for a, b in zip(pts[:-1], pts[1:]): e = b - a; t = np.clip(((u - a[0]) * e[0] + (v - a[1]) * e[1]) / (e @ e), 0, 1); d = np.minimum(d, np.hypot(u - a[0] - t * e[0], v - a[1] - t * e[1]))
        return w - d
    return f


def anyof(*fs): return lambda u, v: np.max([f(u, v) for f in fs], axis=0)


def polygon(pts):
    P = np.array(pts, float)

    def f(u, v):
        ins = np.zeros(np.shape(u), bool); d = np.full(np.shape(u), 9.0)
        for a, b in zip(P, np.roll(P, -1, 0)):
            c = (a[1] > v) != (b[1] > v); ins ^= c & (u < a[0] + (v - a[1]) / (b[1] - a[1] + 1e-15) * (b[0] - a[0])); e = b - a; t = np.clip(((u - a[0]) * e[0] + (v - a[1]) * e[1]) / (e @ e + 1e-15), 0, 1); d = np.minimum(d, np.hypot(u - a[0] - t * e[0], v - a[1] - t * e[1]))
        return np.where(ins, d, -d)
    return f
