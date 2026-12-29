"""Reshapes the game's base bodies into the reference figures. Vertex order, UVs, weights and rig stay as they are."""
import bpy, bmesh, math
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from figures import FACES, FIG

ARMS = ("upperarm", "lowerarm", "hand", "index", "middle", "ring", "pinky", "thumb")
# landmarks of the source heads, metres, rest pose
SRC = {
 "ubc_female": dict(menton=1.5381, chin_y=-.0834, eye=(.0345, -.0591, 1.656), R=.0164, rim=(.0177, .0538, 1.6452, 1.6623),
    brow=((.0135, 1.6715), (.040, 1.682), (.063, 1.675)), nose=(1.617, 1.6045, .0165), lips=(1.598, 1.583, 1.5723, .027), half=(.0737, .0675, .0605, .0475),
    ear=(.0889, 1.672, 1.611), crown=1.7667, neck=1.500),
 "ubc_male": dict(menton=1.5815, chin_y=-.0861, eye=(.0338, -.0659, 1.6986), R=.0149, rim=(.0192, .0516, 1.6852, 1.7044),
    brow=((.0125, 1.7125), (.040, 1.7225), (.061, 1.717)), nose=(1.657, 1.6430, .0165), lips=(1.6373, 1.624, 1.6133, .0265), half=(.0740, .0705, .0637, .0480),
    ear=(.0906, 1.714, 1.650), crown=1.8101, neck=1.535),
}


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def coords(me, name=None):
    n = len(me.vertices); a = np.empty(n * 3)
    (me.shape_keys.key_blocks[name].data if name else me.vertices).foreach_get("co", a)
    return a.reshape(n, 3)


def weights(o):
    """bone name -> weight per vertex"""
    n = len(o.data.vertices); names = [g.name for g in o.vertex_groups]; W = np.zeros((len(names), n))
    for v in o.data.vertices:
        for g in v.groups:
            W[g.group, v.index] = g.weight
    W /= np.maximum(W.sum(0), 1e-9)
    return dict(zip(names, W))


class RBF:
    """Biharmonic interpolation of the landmark displacements (kernel r, affine part)."""
    def __init__(self, src, dst, lam=1e-5):
        self.p = np.asarray(src, float); n = len(self.p)
        K = np.linalg.norm(self.p[:, None] - self.p[None], axis=2) + lam * np.eye(n)
        P = np.c_[np.ones(n), self.p]; A = np.block([[K, P], [P.T, np.zeros((4, 4))]])
        self.c = np.linalg.solve(A, np.r_[np.asarray(dst, float) - self.p, np.zeros((4, 3))])

    def __call__(self, q):
        out = np.empty_like(q)
        for i in range(0, len(q), 4000):
            b = q[i:i + 4000]; K = np.linalg.norm(b[:, None] - self.p[None], axis=2)
            out[i:i + 4000] = b + np.c_[K, np.ones(len(b)), b] @ self.c
        return out


class Head:
    """The face warp of one figure; the same function carries skin, hair, hats and glasses."""
    def __init__(self, fid, co, skin):
        f = FACES[fid]; s = SRC[FIG[fid]["body"]]; self.s = s; self.f = f
        u = f["s"] / f["hs"]                        # crop pixels -> rest metres
        Z = lambda y: s["menton"] + (f["chin"] - y) * u
        depth = f.get("depth", {})
        sk = co[skin]; front = sk[sk[:, 1] < .03]

        def at(x, z, r=.006):                       # skin depth at a front-view position
            d = np.hypot(front[:, 0] - x, front[:, 2] - z); near = d < max(r, d.min() + .001)
            return float(front[near][:, 1].min())

        def rimpoint(z, half):                      # the outline vertex at a height
            b = front[np.abs(front[:, 2] - z) < .007]; b = b[(np.abs(b[:, 0]) <= half * 1.06) & (b[:, 1] < 0)]
            return b[np.argmax(b[:, 0])]
        src, dst = [], []

        def add(a, b, dy=0.0):
            a = np.array(a, float); b = np.array([b[0], a[1] + dy, b[1]], float)
            src.append(a); dst.append(b)
            if abs(a[0]) > 1e-6:
                m = np.array([-1, 1, 1.0]); src.append(a * m); dst.append(b * m)
        ex, ey, ew, eh = f["eye"]; c = np.array(s["eye"]); r = s["rim"]
        self.eye_src = c; self.R = s["R"]; ed = depth.get("eye", 0.0)
        self.eye = np.array([ex * u, c[1] + ed, Z(ey)])
        self.k = ew * u / (r[1] - r[0]) * 1.12                   # eyeball scale
        w2, h2 = ew * u / 2, eh * u / 2; kw, kt, kb = f.get("lid", (1, 1, 1))              # lid: closed-loop correction of the opening
        off = (r[0] + r[1]) / 2 - c[0]
        for x, z, tx, tz in ((r[0], c[2] - .003, -w2 * kw, -.0008), (r[1], c[2] + .001, w2 * kw, .0020), (c[0], r[3], 0, (h2 + .0016) * kt), (c[0], r[2], 0, (-h2 - .0012) * kb)):
            add((x, at(x, z, .004), z), (self.eye[0] + tx + off * .3, self.eye[2] + tz), ed)
        bx0, by0, bx1, by1, bx2, by2, _ = f["brow"]
        for (x, z), tx, ty in zip(s["brow"], (bx0, bx1, bx2), (by0, by1, by2)):
            add((x, at(x, z), z), (tx * u, Z(ty)), depth.get("brow", 0.0))
        self.brow = [(bx0 * u, Z(by0)), (bx1 * u, Z(by1)), (bx2 * u, Z(by2))]; self.brow_t = f["brow"][6] * u
        nt, nb, na = s["nose"]
        add((0, at(0, nt), nt), (0, Z(f["nose"][0])), depth.get("nose", 0.0))
        add((0, -.0945, nb), (0, Z(f["nose"][1])), depth.get("nose", 0.0) * .5)
        add((na, at(na, nt - .006), nt - .006), (f["nose"][2] * u, Z(f["nose"][1] - 7)), depth.get("nose", 0.0) * .5)
        add((0, at(0, c[2]), c[2]), (0, Z(ey)), depth.get("bridge", 0.0))
        add((0, at(0, s["brow"][0][1]), s["brow"][0][1]), (0, Z(by0)), depth.get("brow", 0.0))
        lt, lm, lb, lw = s["lips"]; my, mw, mh = f["mouth"]; md = depth.get("mouth", 0.0)
        for z, ty in ((lt, my - mh), (lm + .0025, my - 1.0), (lm - .0025, my + 1.0), (lb, my + mh * 1.25)):
            add((0, at(0, z, .002), z), (0, Z(ty)), md)
        add((lw, at(lw, lm, .004), lm), (mw * u, Z(my + f.get("droop", 1))), md)
        cd = depth.get("chin", 0.0)
        add((0, -.0714, s["menton"]), (0, s["menton"]), cd)
        add((0, s["chin_y"], s["menton"] + .020), (0, Z(f["chin"] - 24)), cd)
        # outline: eye, nose base, mouth, chin corner
        zs = (c[2], nb, lm, s["menton"] + .024); ty = (ey, f["nose"][1], my, f["chin"] - 27)
        for z, y, h, t in zip(zs, ty, s["half"], f["half"]):
            p = rimpoint(z, h); add(p, (p[0] / h * t * u, Z(y)), depth.get("side", 0.0))
        zc = s["menton"] + .008; b = front[(np.abs(front[:, 2] - zc) < .006) & (front[:, 1] < -.045)]; p = b[np.argmax(b[:, 0])]
        add(p, (f["chinw"] * u, Z(f["chin"] - 9)), cd)
        # the side of the head behind the ears keeps the skull round
        side = sk[(np.abs(sk[:, 2] - (c[2] - .012)) < .012) & (sk[:, 1] > .062) & (sk[:, 1] < .085)]; p = side[np.argmax(side[:, 0])]
        add(p, (p[0] * f["half"][0] * u / s["half"][0], p[2] + self.eye[2] - c[2]))
        # cheek apples
        x, z = .045, (c[2] + nb) / 2 - .008
        add((x, at(x, z), z), (x * f["half"][1] * u / s["half"][1], Z((ey + f["nose"][1]) / 2 + 10)), depth.get("cheek", 0.0))
        eo, et, eb = s["ear"]; to, tt, tb = f["ear"]
        ears = sk[(np.abs(sk[:, 2] - (et + eb) / 2) < .04) & (sk[:, 0] > .078)]
        tip = ears[np.argmax(ears[:, 0])]; top = ears[np.argmax(ears[:, 2])]; low = ears[np.argmin(ears[:, 2])]
        wide = f["half"][0] * u
        add(tip, (to * u, Z(tt + (tb - tt) * .36)), .004); add(top, (wide + (to * u - wide) * .6, Z(tt)), .002); add(low, (wide + (to * u - wide) * (.30 if FIG[fid]["stage"] in ("baby", "child") else .52), Z(tb - 2)), 0)
        zc = s["crown"]; tc = Z(f["crown"]); k = f["half"][0] * u / s["half"][0]; back = depth.get("back", 0.0)
        add((0, .01, zc), (0, tc))
        for q in (.35, .7):
            z = c[2] + (zc - c[2]) * q; b = sk[np.abs(sk[:, 2] - z) < .008]; tz = self.eye[2] + (tc - self.eye[2]) * q
            p = b[np.argmax(b[:, 0])]; add(p, (p[0] * k * f.get("dome", 1.0), tz)); p = b[np.argmin(b[:, 1])]; add((0, p[1], z), (0, tz), depth.get("forehead", 0.0)); p = b[np.argmax(b[:, 1])]; add((0, p[1], z), (0, tz), back)
        add((0, .110, c[2] - .01), (0, self.eye[2] - .01), back)
        # neck ring: stays where it is
        zn = s["neck"]
        for x, y in ((0, 0.0), (0, .10), (.05, .05), (.09, .06)):
            add((x, y, zn), (x, zn)); add((x, y, zn - .06), (x, zn - .06))
        self.warp = RBF(src, dst); self.u = u; self.Z = Z

    def __call__(self, q):
        w = smooth(self.s["neck"] - .02, self.s["neck"] + .035, q[:, 2]) * smooth(.24, .16, np.abs(q[:, 0]))
        return q + (self.warp(q) - q) * w[:, None]


def body_profile(q, W, cfg, arm):
    """Girth along torso and limbs. W: bone weights of the points (skin or cloth), so clothes follow the skin."""
    q = q.copy(); n = len(q); zero = np.zeros(n)
    g = lambda *names: sum((W.get(k, zero) for k in names), zero)
    torso = g("pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r")
    if cfg.get("neck"):                                   # (width, depth) of the neck column, fading out under the jaw and into the shoulders
        w = W.get("neck_01", zero) * cfg.get("neck_fade", 1.0); k = cfg["neck"]; q[:, 0] += q[:, 0] * (k[0] - 1) * w; q[:, 1] += (q[:, 1] - .045) * (k[1] - 1) * w
    if cfg.get("torso"):
        z, sx, sy, yc = np.array(cfg["torso"]).T; o = np.argsort(z)
        fx, fy, cy = (np.interp(q[:, 2], z[o], a[o]) for a in (sx, sy, yc))
        t = np.clip(torso + g("thigh_l", "thigh_r") * smooth(.80, .95, q[:, 2]), 0, 1)
        q[:, 0] += q[:, 0] * (fx - 1) * t; q[:, 1] += (q[:, 1] - cy) * (fy - 1) * t
    B = arm.data.bones
    for bone, prof in cfg.get("limbs", {}).items():
        for sd in "lr":
            b = B[bone + "_" + sd]; a, e = np.array(b.head_local), np.array(b.tail_local)
            kids = {"thigh": "calf_", "calf": "foot_", "upperarm": "lowerarm_", "lowerarm": "hand_"}.get(bone)
            if kids: e = np.array(B[kids + sd].head_local)
            d = e - a; L2 = d @ d; t = (q - a) @ d / L2; k = np.interp(t, [p[0] for p in prof], [p[1] for p in prof])
            axis = a + np.clip(t, -.2, 1.2)[:, None] * d; w = W.get(bone + "_" + sd, zero)
            q += (q - axis) * ((k - 1) * w)[:, None]
    for c, r, push in cfg.get("bumps", ()):
        for sx in ((1,) if c[0] == 0 else (1, -1)):
            m = np.array([sx, 1, 1]); d = ((q - np.array(c) * m) / np.array(r)); f = np.exp(-(d ** 2).sum(1) * 1.5) * np.clip(1 - g("upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r"), 0, 1)
            q += np.array(push) * m * f[:, None]
    return q


def adjacency(me, co):
    key = {}; weld = np.array([key.setdefault(tuple(np.round(p, 5)), len(key)) for p in co])
    e = np.array([x.vertices[:] for x in me.edges]); a, b = weld[e[:, 0]], weld[e[:, 1]]; keep = a != b
    return weld, np.r_[a[keep], b[keep]], np.r_[b[keep], a[keep]], len(key)


def relax(co, adj, rate, passes):
    """Shrink-free low pass on the welded surface."""
    weld, a, b, m = adj; P = np.zeros((m, 3)); P[weld] = co; r = np.zeros(m); np.maximum.at(r, weld, rate); deg = np.maximum(np.bincount(a, minlength=m), 1)[:, None]
    for _ in range(passes):
        for k in (.6, -.615):
            s = np.zeros((m, 3)); np.add.at(s, a, P[b]); P = P + (k * r)[:, None] * (s / deg - P)
    return P[weld]


def link(o, col):
    col.objects.link(o); return o


def pose(arm, cfg, view, sit=False):
    """Stage proportions as bone scales (as the runtime does it) and the A-pose of the sheet; the rest pose is untouched."""
    if cfg.get("rot"):
        import proportions; return proportions.pose(arm, cfg, view)
    e = {}
    for b in arm.data.bones:
        pe = e.get(b.parent.name, 1.0) if b.parent else 1.0; k = cfg["e"].get(b.name, pe); e[b.name] = k
        arm.pose.bones[b.name].scale = (k / pe,) * 3
    view.update()

    def turn(name, axis, deg):
        pb = arm.pose.bones[name]; h = pb.head.copy()
        pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-h) @ pb.matrix; view.update()
    for sd, s in (("l", 1), ("r", -1)):
        for name, axis, deg, mirror in cfg.get("pose_" + ("sit" if sit else "stand"), ()):
            turn(name + "_" + sd, axis, deg * (s if mirror else 1))
    return e


def evaluated(o):
    dg = bpy.context.evaluated_depsgraph_get(); ev = o.evaluated_get(dg); me = ev.to_mesh()
    a = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", a); a = a.reshape(-1, 3); ev.to_mesh_clear()
    M = np.array(o.matrix_world); return a @ M[:3, :3].T + M[:3, 3]


def cut_shell(src, name, field, lift, col, subdiv=1, thick=.0022, mat=None, sub_skin=True):
    """A garment laid on the skin: the part of the body where field(points) > 0, cut along the exact outline, lifted and given a thickness."""
    o = src.copy(); o.data = src.data.copy(); o.name = name; col.objects.link(o)
    if o.data.shape_keys: o.shape_key_clear()
    bm = bmesh.new(); bm.from_mesh(o.data); skin = [i for i, m in enumerate(o.data.materials) if m and m.name.startswith("M_Skin")]
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in skin], context="FACES")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)

    def F():
        return field(np.array([v.co[:] for v in bm.verts]))
    f = F(); bm.verts.ensure_lookup_table(); reach = f > -.03
    bmesh.ops.delete(bm, geom=[x for x in bm.faces if not any(reach[v.index] for v in x.verts)], context="FACES"); bm.verts.index_update()
    if subdiv:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=subdiv, use_grid_fill=True); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.verts.index_update()
    f = F(); new = set(); bm.normal_update(); nl = bm.verts.layers.float_vector.new("lyft"); made = {}
    for v in bm.verts: v[nl] = v.normal
    for ed in bm.edges:                                    # a cut that runs close by a vertex uses that vertex, so no slivers arise
        a, b = ed.verts; fa, fb = f[a.index], f[b.index]
        if fa * fb < 0:
            t = fa / (fa - fb)
            if t < .08: made[a] = 0.0
            elif t > .92: made[b] = 0.0
    for v in made: f[v.index] = 0.0
    for ed in list(bm.edges):
        a, b = ed.verts; fa, fb = f[a.index], f[b.index]
        if fa * fb < 0: new.add(((a, b), fa / (fa - fb), ed))
    for (a, b), t, ed in new:
        na, nb = a[nl].copy(), b[nl].copy(); _, v = bmesh.utils.edge_split(ed, a, t); made[v] = 0.0; v[nl] = na.lerp(nb, t).normalized()
    for fc in list(bm.faces):
        vs = [v for v in fc.verts if v in made]
        if len(vs) == 2 and not any(set(ed.verts) == set(vs) for ed in fc.edges):
            bmesh.utils.face_split(fc, vs[0], vs[1])
    bm.verts.index_update(); val = F()
    for v in made: val[v.index] = 0.0
    bmesh.ops.delete(bm, geom=[x for x in bm.faces if np.mean([val[v.index] for v in x.verts]) <= 0], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.normal_update()
    L = lift if callable(lift) else (lambda p: np.full(len(p), lift))
    h = L(np.array([v.co[:] for v in bm.verts]))
    for v, k in zip(bm.verts, h): v.co += v[nl] * float(k)
    bm.to_mesh(o.data); bm.free()
    o.data.materials.clear()
    if mat: o.data.materials.append(mat)
    for p in o.data.polygons: p.material_index = 0
    if thick:
        s = o.modifiers.new("Tjocklek", "SOLIDIFY"); s.thickness = thick; s.offset = -1; s.use_rim = True
        while o.modifiers[0].name != s.name: o.modifiers.move(len(o.modifiers) - 1, 0)
    return o


def keep_outside(co, surf_co, tris, gap, only=None):
    """Pushes sunken cloth points to at least gap above the surface."""
    T = BVHTree.FromPolygons([Vector(p) for p in surf_co], [tuple(t) for t in tris]); out = co.copy()
    for i, p in enumerate(co):
        if only is not None and not only[i]: continue
        h, nrm, _, d = T.find_nearest(Vector(p), .06)
        if h is None: continue
        s = (Vector(p) - h).dot(nrm)
        if s < gap: out[i] = np.array(h + nrm * gap) if s > -.05 else p
    return out


def facets(me, co, size, blend, sharp=1.2):
    """Planes with purpose: neighbouring faces that share a direction are gathered into patches; the normals lean towards the patch's own."""
    from mathutils.kdtree import KDTree
    F = np.array([p.vertices[:] for p in me.polygons]); X = co[F].mean(1); N = np.cross(co[F[:, 1]] - co[F[:, 0]], co[F[:, 2]] - co[F[:, 0]]); ar = np.linalg.norm(N, axis=1); N /= np.maximum(ar, 1e-12)[:, None]
    key = {}; weld = np.array([key.setdefault(tuple(np.round(p, 5)), len(key)) for p in co]); V = np.zeros((len(key), 3))
    for j in range(3): np.add.at(V, weld[F[:, j]], N * ar[:, None])
    V /= np.maximum(np.linalg.norm(V, axis=1), 1e-12)[:, None]; V = V[weld]
    half = X[:, 0] >= -1e-6; Xs = X.copy(); Ns = N.copy(); Xs[~half, 0] *= -1; Ns[~half, 0] *= -1           # mirrored, so both halves get the same planes
    cell = {}; lab = np.array([cell.setdefault((*np.floor(x / s + .37).astype(int), int(np.argmax(np.abs(n))), n[np.argmax(np.abs(n))] > 0), len(cell)) for x, s, n in zip(Xs, size, Ns)])
    for _ in range(9):
        k = lab.max() + 1; w = np.bincount(lab, ar, k); ok = w > 0
        C = np.stack([np.bincount(lab, ar * Xs[:, i], k) for i in range(3)], 1) / np.maximum(w, 1e-12)[:, None]; M = np.stack([np.bincount(lab, ar * Ns[:, i], k) for i in range(3)], 1); M /= np.maximum(np.linalg.norm(M, axis=1), 1e-12)[:, None]
        idx = np.nonzero(ok)[0]; t = KDTree(len(idx))
        for i in idx: t.insert(Vector(C[i]), int(i))
        t.balance(); new = lab.copy()
        for f in range(len(X)):
            c = [i for _, i, _ in t.find_n(Vector(Xs[f]), 9)]; d = ((C[c] - Xs[f]) ** 2).sum(1) / size[f] ** 2 + sharp * ((M[c] - Ns[f]) ** 2).sum(1); new[f] = c[int(np.argmin(d))]
        lab = new
    P = M[lab]; P[~half, 0] *= -1; b = blend[:, None, None]; L = V[F] * (1 - b) + P[:, None, :] * b; L /= np.maximum(np.linalg.norm(L, axis=2, keepdims=True), 1e-9)
    me.shade_smooth(); me.normals_split_custom_set([tuple(v) for v in L.reshape(-1, 3)])
    a = me.attributes.get("Facett") or me.attributes.new("Facett", "FLOAT", "FACE"); rnd = np.random.default_rng(3).random(lab.max() + 1); a.data.foreach_set("value", rnd[lab].astype(np.float32))
    return lab
