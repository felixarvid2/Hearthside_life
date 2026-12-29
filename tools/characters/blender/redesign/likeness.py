"""Draws the young figures towards the reference boards: outline first, then hair, then the painted surface.

Everything works in board pixels: x from the figure's middle, y downwards, 747 is the ground. Needs the boards (--refs).
outline()  moves the skin until its silhouette is the board's (both halves alike, depth untouched)
hair()     does the same for the visible hair
paint()    renders the figure as the board shows it and gives skin, eyes and hair the colour that is missing
"""
import os, math
import bpy
import numpy as np
from mathutils import Vector
import figures as FG, geometry as G, surface as S

Z = 3                                                      # samples per board pixel
HW = dict(baby=140, child=178, teen=195)
TOP = dict(F_baby=492, M_baby=488, F_child=170, M_child=162, F_teen=62, M_teen=52)          # first row that belongs to the figure
CHIN = dict(F_baby=616, M_baby=615, F_child=289, M_child=285, F_teen=181, M_teen=173)
BROW = dict(F_baby=562, M_baby=562, F_child=223, M_child=221, F_teen=112, M_teen=105)       # upper edge of the brows
HEADX = dict(F_baby=0, M_baby=0, F_child=2.4, M_child=1.3, F_teen=2.0, M_teen=1.7)          # the drawn head sits a little beside the middle
INNER = dict(baby=36, child=31, teen=30)                   # half width of the bare face at the brows
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)
_cache = {}


def load(path):
    im = bpy.data.images.load(path, check_existing=False); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(h, w, 4)[::-1, :, :3].astype(np.float64)


def cubic(a, x, y):
    """Catmull-Rom sample of a[y, x] on the grid x × y."""
    def k(n, t):
        i = np.floor(t).astype(int); f = t - i; return [np.clip(i + j - 1, 0, n - 1) for j in range(4)], [-.5 * f ** 3 + f * f - .5 * f, 1.5 * f ** 3 - 2.5 * f * f + 1, -1.5 * f ** 3 + 2 * f * f + .5 * f, .5 * f ** 3 - .5 * f * f]
    iy, ky = k(a.shape[0], y); ix, kx = k(a.shape[1], x); r = sum(a[iy[j]] * ky[j][:, None, None] for j in range(4)); return np.clip(sum(r[:, ix[j]] * kx[j][None, :, None] for j in range(4)), 0, 1)


def blur(a, r, passes=3):
    """Box blur, repeated; a may have channels."""
    r = int(max(r, 0))
    if r == 0: return a
    for _ in range(passes):
        for ax in (0, 1):
            p = np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in range(a.ndim)], mode="edge"); c = np.cumsum(p, ax); n = a.shape[ax]
            a = (np.take(c, range(2 * r + 1, 2 * r + 1 + n), ax) - np.take(c, range(0, n), ax)) / (2 * r + 1)
    return a


def erode(m, n):
    for _ in range(n): m = m & np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1)
    return m


def board(fid, refs):
    """The figure's window of the board and what every pixel shows."""
    if fid in _cache: return _cache[fid]
    st = fid[2:]; hw = HW[st]; a = load(os.path.join(refs, "female.png" if fid[0] == "F" else "male.png")); y = np.arange((760) * Z) / Z; x = np.arange(2 * hw * Z) / Z - hw
    # the head's drawn offset is taken out, so the model's middle is the picture's middle
    I = cubic(a, x + FG.BOARD_X[fid], y); J = cubic(a, x + FG.BOARD_X[fid] + HEADX[fid], y); t = np.clip((CHIN[fid] + 22 - y) / 18, 0, 1)[:, None, None]; I = I * (1 - t) + J * t
    X, Y = np.meshgrid(x, y); r, g, b = I[..., 0], I[..., 1], I[..., 2]; ch = I.max(2) - I.min(2); lum = I @ [.3, .59, .11]
    cloth = ((b - r > .06) & (ch > .07)) if st != "baby" else ((g - r > -.04) & (g - b > .018) & (np.arange(len(I))[:, None] / Z > CHIN[fid] - 9) & (np.abs(X) > np.where(Y > CHIN[fid] + 6, 0, 17)))
    fg = (ch > .055) | cloth; low = Y > 700; fg &= ~low | (ch > .16) | cloth; fg &= Y > TOP[fid] - 12
    m = blur(fg.astype(float), 1, 2) > .5; up = CHIN[fid] - BROW[fid]; m |= (Y > BROW[fid] - 2) & (Y < BROW[fid] + up * .5) & (np.abs(X) < INNER[st] - 4); cloth &= m & (Y > CHIN[fid] + (4 if st != "baby" else -9))
    near = (Y < CHIN[fid] + (18 if st != "baby" else -20)); hair = m & near & (((lum < .30) | (b / np.maximum(r, .01) < .49)) if st != "baby" else ((lum < .50) & (b / np.maximum(r, .01) < .60) & (Y < CHIN[fid] - 42))); up = CHIN[fid] - BROW[fid]
    q = np.clip((Y - BROW[fid]) / up, 0, 1); face = (Y > BROW[fid] - 2) & (Y < CHIN[fid]) & (np.abs(X) < INNER[st] * (1 - .35 * q ** 3)); hair &= ~face
    if fid == "F_teen": hair |= m & (X < -20) & (X > -34) & (Y > CHIN[fid] - 14) & (Y < CHIN[fid] + 18) & (lum < .30)
    hair = blur(hair.astype(float), 1, 2) > .5
    dark = (Y < CHIN[fid] + 24) & (np.abs(X) > INNER[st] * (1 - .35 * q ** 3) - 3) & ((lum < (.36 if fid != "F_child" else .44)) | ((b / np.maximum(r, .01) < .585) & (lum < .52) & (st == "baby") & ((Y < BROW[fid] + 8) | (np.abs(X) < INNER[st] + 2))))          # hair and its shade beside the face, no skin colour
    _cache[fid] = dict(dark=dark, I=I, fg=m, cloth=cloth, hair=hair & m, face=face, skin=m & ~cloth & ~hair, x=x, y=y, hw=hw); return _cache[fid]


def zbuffer(P, D, ids, shape):
    """Front-most id and depth per pixel; P (n,3,2) in pixels, D (n,3) depth (small is near)."""
    h, w = shape; B = np.full(shape, 9e9); O = np.full(shape, -1, np.int32); lo = np.floor(P.min(1)).astype(int); hi = np.ceil(P.max(1)).astype(int) + 1
    for i in range(len(P)):
        x0, y0 = max(lo[i, 0], 0), max(lo[i, 1], 0); x1, y1 = min(hi[i, 0], w), min(hi[i, 1], h)
        if x1 <= x0 or y1 <= y0: continue
        (ax, ay), (bx, by), (cx, cy) = P[i]; d = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(d) < 1e-9: continue
        X = np.arange(x0, x1)[None, :]; Y = np.arange(y0, y1)[:, None]; u = ((bx - X) * (cy - Y) - (cx - X) * (by - Y)) / d; v = ((cx - X) * (ay - Y) - (ax - X) * (cy - Y)) / d; t = 1 - u - v
        z = u * D[i, 0] + v * D[i, 1] + t * D[i, 2]; b = B[y0:y1, x0:x1]; m = (u >= -1e-6) & (v >= -1e-6) & (t >= -1e-6) & (z < b); b[m] = z[m]; O[y0:y1, x0:x1][m] = ids[i]
    return O, B


def pull(px, mask, ref, hw, reach, sigma, rows, inset=None, sym=True, step=2):
    """Displacement (board pixels) of the points px that carries the outline of mask to the outline of ref."""
    M = blur(mask.astype(float), 2); R = blur(ref.astype(float), 2); gy, gx = np.gradient(M); ry, rx = np.gradient(R); e = mask & ~erode(mask, 1); yy, xx = np.nonzero(e); k = (yy // step + xx // step * 7919) ; o = np.random.default_rng(1).permutation(len(yy))[: max(400, len(yy) // 3)]; yy, xx = yy[o], xx[o]
    ok = (yy / Z > rows[0]) & (yy / Z < rows[1]) & (xx > 3) & (xx < mask.shape[1] - 4); yy, xx = yy[ok], xx[ok]; n = -np.stack([gx[yy, xx], gy[yy, xx]], 1); l = np.linalg.norm(n, axis=1); ok = l > 1e-4; yy, xx, n = yy[ok], xx[ok], n[ok] / l[ok][:, None]
    T = np.arange(-reach * Z, reach * Z + 1); sx = np.clip(np.rint(xx[:, None] + n[:, :1] * T).astype(int), 0, mask.shape[1] - 1); sy = np.clip(np.rint(yy[:, None] + n[:, 1:] * T).astype(int), 0, mask.shape[0] - 1); v = ref[sy, sx]; cr = v[:, :-1] & ~v[:, 1:]
    nn = -np.stack([rx[sy, sx], ry[sy, sx]], 2); nn /= np.maximum(np.linalg.norm(nn, axis=2, keepdims=True), 1e-6); cr &= (nn * n[:, None, :]).sum(2)[:, :-1] > .25; cost = np.where(cr, np.abs(T[:-1] + .5), 1e9); j = cost.argmin(1); good = cost[np.arange(len(j)), j] < 1e8
    t = (T[j] + .5) / Z
    if inset is not None: t = t - inset[np.clip(np.rint(yy + n[:, 1] * (t * Z - 4)).astype(int), 0, mask.shape[0] - 1), np.clip(np.rint(xx + n[:, 0] * (t * Z - 4)).astype(int), 0, mask.shape[1] - 1)]
    c = np.stack([xx / Z - hw, yy / Z], 1)[good]; d = (n * t[:, None])[good]
    if len(c) == 0: return np.zeros_like(px), 0.0
    def field(q):
        out = np.zeros_like(q)
        for i in range(0, len(q), 3000):
            a = q[i:i + 3000]; w = np.exp(-((a[:, None] - c[None]) ** 2).sum(2) / (2 * (sigma[i:i + 3000][:, None] if np.ndim(sigma) else sigma) ** 2)); out[i:i + 3000] = (w @ d) / (w.sum(1, keepdims=True) + .6)
        return out
    D = field(px)
    if sym: m = np.array([-1, 1.0]); D = (D + field(px * m) * m) / 2
    return D, float(np.abs(t[good]).mean())


def skin_matrix(W, cfg, arm):
    """Linear part of the skinning per vertex, as proportions.lbs uses it."""
    e, R = {}, {}; n = len(next(iter(W.values()))); A = np.zeros((n, 3, 3)); tot = np.zeros(n)
    for b in arm.data.bones:
        p = b.parent.name if b.parent else None; e[b.name] = cfg["e"].get(b.name, e.get(p, 1.0)); R[b.name] = cfg["rot"].get(b.name, R.get(p, np.eye(3)) if p and not p.startswith(("clavicle", "pelvis", "spine")) else np.eye(3)); w = W.get(b.name)
        if w is not None and w.any(): A += w[:, None, None] * R[b.name] * e[b.name]; tot += w
    return A / np.maximum(tot, 1e-6)[:, None, None]


def outline(fid, co, W, cfg, arm, tris, skin, refs, relax, turns=9):
    """Skin only; cloth is cut from it afterwards and follows."""
    import proportions as PR
    B = board(fid, refs); mpp = cfg["mpp"]; hw = B["hw"]; ref = B["skin"] | B["cloth"]; A = skin_matrix(W, cfg, arm); es = np.cbrt(np.maximum(np.linalg.det(A), 1e-9)); ok = np.linalg.det(A) > .05 * PR.lbs(co, W, cfg, arm)[1] ** 3; inv = PR.back_to_rest(A, es); inv[ok] = np.linalg.inv(A[ok]); T = np.array([t for t in tris if skin[t[0]]]); T = np.r_[T[:, [0, 1, 2]], T[:, [0, 2, 3]]] if T.shape[1] == 4 else T
    turns = 9 if fid[2:] == "baby" else 13; base = co.copy(); inset = B["cloth"] * 1.3; ear = BROW[fid] + (CHIN[fid] - BROW[fid]) * .22; hd = W["Head"]; thumb = np.clip(sum(W[n] for n in W if n.startswith("thumb")), 0, 1); fingers = np.clip(sum(W[n] for n in W if n.startswith(("index", "middle", "ring", "pinky"))), 0, 1); T = T[thumb[T].max(1) < .5]
    for i in range(turns):
        post = PR.lbs(co, W, cfg, arm)[0]; px = np.stack([post[:, 0] / mpp, FG.GROUND - post[:, 2] / mpp], 1); q = np.stack([(px[:, 0] + hw) * Z, px[:, 1] * Z], 1); ids, _ = zbuffer(q[T], post[T][:, :, 1], np.zeros(len(T), int), ref.shape); m = ids >= 0
        s = np.maximum(np.interp(i, [0, turns - 1], [15, 5.0 if fid[2:] == "baby" else 3.4]), np.maximum(16 * thumb, 9 * fingers)); D, err = pull(px, m, ref, hw, (26 if fid[2:] == "baby" else 16) if i < 4 else 10, s, (ear, 741), inset); f = G.smooth(ear - 4, ear + 10, px[:, 1]); D *= (f * skin)[:, None] * .8
        D[:, 1] = np.where(px[:, 1] + D[:, 1] > FG.GROUND, np.minimum(D[:, 1], np.maximum(FG.GROUND - px[:, 1], 0)), D[:, 1]); d3 = np.stack([D[:, 0], np.zeros(len(D)), -D[:, 1]], 1) * mpp; co = co + np.einsum("nij,nj->ni", inv, d3)
        if i in (0, turns - 1): print("DBG", fid, "outline", i, "mean gap %.2f px" % err, "overlap %.3f" % ((m & ref)[int(CHIN[fid] * Z):].sum() / (m | ref)[int(CHIN[fid] * Z):].sum()))
    far = co - base; l = np.linalg.norm(far, axis=1); return base + far * (np.minimum(l, .09) / np.maximum(l, 1e-9))[:, None]


def posed(F, o=None):
    """World positions of an object's vertices from its bone weights, whatever modifiers hide."""
    o = o or F["body"]; arm = F["arm"]; co = G.coords(o.data); W = G.weights(o); out = np.zeros_like(co); tot = np.zeros(len(co))
    for n, w in W.items():
        pb = arm.pose.bones.get(n)
        if pb is None or not w.any(): continue
        M = np.array(arm.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted()); out += (co @ M[:3, :3].T + M[:3, 3]) * w[:, None]; tot += w
    return out / np.maximum(tot, 1e-6)[:, None]


def triangles(me): me.calc_loop_triangles(); a = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get("vertices", a); m = np.empty(len(me.loop_triangles), int); me.loop_triangles.foreach_get("material_index", m); return a.reshape(-1, 3), m


def front(F):
    """What the board camera sees: 0 skin, 1 eyes, 2 hair, 3 the sheet's own suit, 4 other."""
    B = F["board"]; mpp = F["cfg"]["mpp"]; P, D, K = [], [], []; x0 = F["arm"].location.x
    for o in F["col"].all_objects:
        if o.type != "MESH" or o.hide_render: continue
        t, m = triangles(o.data); p = posed(F, o); q = np.stack([((p[:, 0] - x0) / mpp + B["hw"]) * Z, (FG.GROUND - p[:, 2] / mpp) * Z], 1); P.append(q[t]); D.append(p[t][:, :, 1])
        if o is F["body"]: names = [x.name if x else "" for x in o.data.materials]; K.append(np.array([0 if names[i].startswith("M_Skin") else 1 for i in m]))
        else: K.append(np.full(len(t), 2 if o.name.endswith("Hår") else 3 if o.name.endswith(("_Body", "_Drakt")) else 4))
    return zbuffer(np.concatenate(P), np.concatenate(D), np.concatenate(K), B["fg"].shape)


def hair(F, refs, turns=9):
    """The visible hair takes the shape of the drawn hair, outwards and along the forehead."""
    B = F["board"] = board(F["id"], refs); o = next((x for x in F["col"].all_objects if x.name.endswith("Hår")), None)
    if o is None: return
    mpp = F["cfg"]["mpp"]; x0 = F["arm"].location.x; e = F["cfg"]["e"]["Head"]; me = o.data; base = G.coords(me); me0 = F["body"].data; tr, m = triangles(me0); sk = m == len(me0.materials) - 1; sco = G.coords(me0)
    from mathutils.bvhtree import BVHTree
    T = BVHTree.FromPolygons([Vector(v) for v in sco], [tuple(int(j) for j in t) for t in tr[sk]])
    def side(co):
        s = np.zeros(len(co)); H = np.zeros_like(co); N = np.zeros_like(co)
        for i, p in enumerate(co):
            h, n, _, d = T.find_nearest(Vector(p))
            if h is not None: s[i] = (Vector(p) - h).dot(n); H[i] = h; N[i] = n
        return s, H, N
    s0 = side(base)[0]; co = base.copy(); low = CHIN[F["id"]] + 22
    for i in range(turns):
        ids, _ = front(F); vis = ids == 2; p = posed(F, o); px = np.stack([(p[:, 0] - x0) / mpp, FG.GROUND - p[:, 2] / mpp], 1); D, err = pull(px, vis, B["hair"], B["hw"], 24 if i < 4 else 8, np.interp(i, [0, turns - 1], [13, 3.0]), (0, low), sym=False)
        if F["id"][2:] == "baby": mid = np.median(p[:, 1]); D *= (1 - .75 * G.smooth(mid, mid + .05, p[:, 1]))[:, None]          # the hairline moves, not the back of the head
        co = co + np.stack([D[:, 0], np.zeros(len(D)), -D[:, 1]], 1) * mpp / e * .8; s, H, N = side(co); k = (s0 > .0005) & (s < np.minimum(s0, .004)); co[k] = H[k] + N[k] * np.minimum(s0[k], .004)[:, None]; me.vertices.foreach_set("co", co.ravel()); me.update()
        if i in (0, turns - 1): print("DBG", F["id"], "hair", i, "mean gap %.2f px" % err, "overlap %.3f" % ((vis & B["hair"]).sum() / max((vis | B["hair"]).sum(), 1)))

    # the ears are drawn in front of the hair
    t0 = tr[sk]; bp = posed(F); q = np.stack([((bp[:, 0] - x0) / mpp + B["hw"]) * Z, (FG.GROUND - bp[:, 2] / mpp) * Z], 1); zs = zbuffer(q[t0], bp[t0][:, :, 1], np.zeros(len(t0), int), B["fg"].shape)[1]; X, Y = np.meshgrid(B["x"], B["y"]); ear = B["skin"] & (np.abs(X) > INNER[F["id"][2:]] + 3) & (Y > BROW[F["id"]] + 4) & (Y < CHIN[F["id"]] - 4); ear = ~erode(~ear, 2 * Z)
    zs = np.where(zs < 1e8, zs, -9e9); p = posed(F, o); xi = np.clip(np.rint(((p[:, 0] - x0) / mpp + B["hw"]) * Z).astype(int), 0, ear.shape[1] - 1); yi = np.clip(np.rint((FG.GROUND - p[:, 2] / mpp) * Z).astype(int), 0, ear.shape[0] - 1); back = np.where(ear[yi, xi], np.clip(zs[yi, xi] + .012 - p[:, 1], 0, .06), 0); co[:, 1] += back / e; me.vertices.foreach_set("co", co.ravel()); me.update()


def fill(v, ok):
    """Spreads the known values over the gaps, from near to far."""
    w = ok.astype(float); a = v * w[..., None]; out = v.copy(); left = ~ok
    for r in (2, 5, 12, 30, 80, 200):
        W = blur(w, r, 2); A = blur(a, r, 2); g = left & (W > .02); out[g] = (A[g] / W[g][:, None]); left &= ~g
    if left.any(): out[left] = (a.sum((0, 1)) / max(w.sum(), 1))
    s = blur(out, 2, 2); return np.where(ok[..., None], out, s)


def pick(a, x, y):
    """Bilinear samples of a at pixel positions."""
    h, w = a.shape[:2]; x = np.clip(x, 0, w - 1.001); y = np.clip(y, 0, h - 1.001); i, j = x.astype(int), y.astype(int); u, v = (x - i)[:, None], (y - j)[:, None]; return (a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - v) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * v


def pixels(im): a = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(a); return a.reshape(im.size[1], im.size[0], 4)


def planar(F, o, k, tag, n=512):
    """Hair and suit get a picture of their own: the left half is seen from the front, the right half from behind. It holds a factor, so the piece can still be tinted."""
    if o is None: return None
    B = F["board"]; me = o.data; p = posed(F, o); mpp = F["cfg"]["mpp"]; q = np.stack([(p[:, 0] - F["arm"].location.x) / mpp, FG.GROUND - p[:, 2] / mpp], 1); lo, hi = q.min(0) - 3, q.max(0) + 3; s = max(hi - lo); uv = me.uv_layers.new(name="Bild"); no = np.array([f.normal[:] for f in me.polygons]); zb = front(F)[1]; c = np.array([p[list(f.vertices)].mean(0) for f in me.polygons]); cx = np.clip(np.rint(((c[:, 0] - F["arm"].location.x) / mpp + B["hw"]) * Z).astype(int), 0, zb.shape[1] - 1); cy = np.clip(np.rint((FG.GROUND - c[:, 2] / mpp) * Z).astype(int), 0, zb.shape[0] - 1); seen = (c[:, 1] < zb[cy, cx] + .012) & (F["id"][2:] == "baby"); a = np.empty((len(me.loops), 2))
    for f in me.polygons:
        r = q[list(f.vertices)]; u = (r - lo) / s; u[:, 1] = 1 - u[:, 1]
        a[f.loop_start:f.loop_start + f.loop_total] = np.stack([u[:, 0] * .5 + (.5 if no[f.index][1] > -.12 and not seen[f.index] else 0), u[:, 1]], 1)
    uv.data.foreach_set("uv", a.ravel()); im = S.image(F["id"] + "_" + tag, np.full((n, 2 * n, 3), .5), False); m = me.materials[0] = me.materials[0].copy(); nt = m.node_tree; b = nt.nodes["Principled BSDF"]; ln = b.inputs["Base Color"].links; old = ln[0].from_socket if ln else None; flat = b.inputs["Base Color"].default_value[:3]; t = nt.nodes.new("ShaderNodeTexImage"); t.image = im; um = nt.nodes.new("ShaderNodeUVMap"); um.uv_map = "Bild"; nt.links.new(um.outputs[0], t.inputs[0])
    two = nt.nodes.new("ShaderNodeVectorMath"); two.operation = "SCALE"; two.inputs["Scale"].default_value = 2.0; nt.links.new(t.outputs[0], two.inputs[0]); mu = nt.nodes.new("ShaderNodeVectorMath"); mu.operation = "MULTIPLY"; mu.inputs[0].default_value = flat; old and nt.links.new(old, mu.inputs[0]); nt.links.new(two.outputs[0], mu.inputs[1]); nt.links.new(mu.outputs[0], b.inputs["Base Color"])
    return dict(k=k, o=o, im=im, lo=lo, s=s, n=n, f=np.ones((n, 2 * n, 3)))


def paint(F, refs, shot, turns=3):
    """shot(path, x, row, width, height, res) renders the board's view of the figure."""
    B = F["board"] = board(F["id"], refs); fid = F["id"]; mpp = F["cfg"]["mpp"]; hw = B["hw"]; me = F["body"].data; names = [m.name if m else "" for m in me.materials]; ids, zb = front(F); find = lambda *e: next((x for x in F["col"].all_objects if x.name.endswith(e)), None); PL = [q for q in (planar(F, find("Hår"), 2, "har"), planar(F, find("_Body", "_Drakt"), 3, "drakt", 768)) if q]; y0 = TOP[fid] - 12; y1 = 760; parts = []; po = posed(F); edge = (BROW[fid] + (CHIN[fid] - BROW[fid]) * .30) * Z
    nv = np.zeros_like(po); tr, mt = triangles(me); fn = np.cross(po[tr[:, 1]] - po[tr[:, 0]], po[tr[:, 2]] - po[tr[:, 0]])
    for j in range(3): np.add.at(nv, tr[:, j], fn)
    key = {}; weld = np.array([key.setdefault(tuple(np.round(p, 5)), len(key)) for p in G.coords(me)]); sv = np.zeros((len(key), 3)); np.add.at(sv, weld, nv); nv = sv[weld]; nv /= np.maximum(np.linalg.norm(nv, axis=1), 1e-12)[:, None]
    for k, tag in ((0, "M_Skin"), (1, "M_Eyes")):
        slot = next(i for i, n in enumerate(names) if n.startswith(tag)); tex = next(n.image for n in me.materials[slot].node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB"); size = tex.size[0]; P = S.raster_attr(me, slot, size, po)[0]; N = S.raster_attr(me, slot, size, nv)[0]; M = np.abs(P).sum(2) > 0
        ys, xs = np.nonzero(M); p = P[ys, xs]; n = N[ys, xs]; n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]; X = ((p[:, 0] - F["arm"].location.x) / mpp + hw) * Z; Y = (FG.GROUND - p[:, 2] / mpp) * Z; xi, yi = np.clip(np.rint(X).astype(int), 0, ids.shape[1] - 1), np.clip(np.rint(Y).astype(int), 0, ids.shape[0] - 1)
        see = p[:, 1] < zb[yi, xi] + .006 + .010 * np.clip(1 + n[:, 1], 0, 1); w = G.smooth(*((.26, .62) if k == 0 else (.14, .52)), -n[:, 1]) * see; deep = np.clip((Y / Z - BROW[fid]) / (CHIN[fid] - BROW[fid]), 0, 1) ** 3 * 13; zone = (G.smooth(28, 22, np.abs(X / Z - hw) + deep) * G.smooth(BROW[fid] - 6, BROW[fid], Y / Z) * G.smooth(CHIN[fid] + 2, CHIN[fid] - 4, Y / Z) * (p[:, 1] < zb[yi, xi] + .022)); w = np.maximum(w, zone) if k == 0 else w          # lid and lip folds take the drawn colour too
        parts.append(dict(k=k, h=(w * G.smooth(*((.08, .32) if fid[2:] == "baby" else (.55, .85)), -n[:, 1]) * G.smooth(edge, edge - 8 * Z, Y))[:, None], tex=tex, M=M, at=(ys, xs), X=X, Y=Y, w=w[:, None], c=lin(np.clip(pixels(tex)[ys, xs, :3], 0, 1).astype(np.float64))))
    head = (B["y"] < CHIN[fid] + 3)[:, None]; ref = lin(B["I"]); near = erode(B["fg"], 3); good = {0: near & erode(B["skin"] | (head & ~B["cloth"] & ~B["hair"]), 4) & erode(~B["dark"], 3), 1: near, 2: erode(B["hair"], 2), 3: erode(B["cloth"], 3)}; roots = near & B["hair"] & (B["y"] < CHIN[fid])[:, None] & (fid[2:] == "baby" or fid == "F_teen")
    for i in range(turns):
        path = os.path.join(bpy.app.tempdir, "likeness.png"); shot(path, F["arm"].location.x, (y0 + y1) / 2, 2 * hw, y1 - y0, Z); R = np.zeros_like(ref); a = load(path); R[y0 * Z:y0 * Z + a.shape[0]] = lin(a)[: R.shape[0] - y0 * Z]; L = np.log(ref + .004) - np.log(R + .004); tint = np.clip(L - L.mean(2, keepdims=True), -.7, .7); L = L.mean(2, keepdims=True)
        for q in parts:
            ok = erode(ids == q["k"], 2 if q["k"] == 0 else 0) & good[q["k"]]; ok[: y0 * Z] = False; C = np.clip(L, -3, .6) + tint; v = fill(C, ok); v[: y0 * Z] = v[y0 * Z]; h = fill(C, ok | (erode(ids == 0, 2) & roots)) if q["k"] == 0 else v; soft = blur(v, 26) if q["k"] == 0 else v; val = pick(h, q["X"], q["Y"]) * q["h"] + pick(v, q["X"], q["Y"]) * (q["w"] - q["h"]) + pick(soft, q["X"], q["Y"]) * (1 - q["w"]); c = q["c"] * np.exp(val * (1 if i == 0 else .8)); q["c"] = np.clip(c / np.maximum(c.max(1, keepdims=True) / .90, 1), .002, .92)          # too bright a colour is lowered as a whole, or it turns green
            C = np.zeros((*q["M"].shape, 3)); C[q["at"]] = srgb(q["c"]); C = S.dilate(C, q["M"], 6); px = np.dstack([C, np.ones(C.shape[:2])]).astype(np.float32); q["tex"].pixels.foreach_set(px.ravel()); q["tex"].update(); q["tex"].pack()
        for HU in PL:
            ok = erode(ids == HU["k"], 1) & good[HU["k"]]; v = fill(np.clip(L, *((-2.2, 1.2) if HU["k"] == 2 else (-.8, 1.8 if fid[2:] == "baby" else .6))) + tint, ok); v = blur(v, 8) if HU["k"] == 3 and fid[2:] == "baby" else v; n = HU["n"]; u, w = np.meshgrid((np.arange(n) + .5) / n, 1 - (np.arange(n) + .5) / n); X = (u * HU["s"] + HU["lo"][0] + hw) * Z; Y = (w * HU["s"] + HU["lo"][1]) * Z; g = np.exp(pick(v, X.ravel(), Y.ravel()).reshape(n, n, 3)); mean = np.exp(blur(v, 40)); back = pick(mean, X.ravel(), Y.ravel()).reshape(n, n, 3)
            HU["f"][:, :n] *= g; HU["f"][:, n:] *= back; HU["im"].pixels.foreach_set(np.dstack([np.clip(HU["f"] / 2, 0, 1), np.ones((n, 2 * n))]).astype(np.float32).ravel()); HU["im"].update(); HU["im"].pack()
        m = near & (ids >= 0) & (ids < 4); print("DBG", fid, "paint", i, "mean colour error %.4f" % np.abs(srgb(R) - B["I"])[m].mean())
