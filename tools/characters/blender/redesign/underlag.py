"""The one-piece base suit of children and teens in two parts: a top and shorts. Teens also get a short top and short shorts,
chosen per garment. Chest and hips are always covered by one top and one pair of shorts; the file has no skin there."""
import bpy, bmesh
import numpy as np
from mathutils.kdtree import KDTree
import tailor as T, surface as S, profil

SHORT = .060                                              # short shorts end this far below the crotch (metres on an adult)


def weights(f, o):
    ix = {b: i for i, b in enumerate(f.bones)}; gi = [ix.get(g.name, -1) for g in o.vertex_groups]; W = np.zeros((len(o.data.vertices), len(f.bones)))
    for v in o.data.vertices:
        for g in v.groups:
            if gi[g.group] >= 0: W[v.index, gi[g.group]] = g.weight
    return W / np.maximum(W.sum(1, keepdims=True), 1e-9)


def posed(f, o): return f.pose(T.coords(o.data), weights(f, o))


def part(f, src, name, keep):
    """A copy of a base garment, cut where keep(points in the pose) changes sign. UVs and weights come along."""
    s = bpy.data.objects[f.id + "_" + src]; o = s.copy(); o.data = s.data.copy(); o.name = o.data.name = f.id + "_" + name; o.animation_data_clear(); bpy.data.collections[f.id + "_Klader"].objects.link(o); val = keep(posed(f, s))
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); c = {v: float(val[v.index]) for v in bm.verts}
    for v in c:
        if abs(c[v]) < 6e-4: c[v] = 0.0
    for e in list(bm.edges):
        a, b = e.verts
        if c[a] * c[b] < 0: t = c[a] / (c[a] - c[b]); _, v = bmesh.utils.edge_split(e, a, t); c[v] = 0.0
    for fc in list(bm.faces):
        z = [v for v in fc.verts if c[v] == 0.0]
        if len(z) == 2 and len(fc.verts) > 3 and not any(set(e.verts) == set(z) for e in fc.edges): bmesh.utils.face_split(fc, z[0], z[1])
    bmesh.ops.delete(bm, geom=[x for x in bm.faces if sum(c[v] for v in x.verts) <= 0], context="FACES"); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.to_mesh(o.data); bm.free(); return o


def skin_faces(f):
    me = f.body.data; k = [i for i, m in enumerate(me.materials) if "Skin" in m.name]; return T.tris_of(me, lambda p: p.material_index in k)


def edges_of_skin(f):
    """Where the skin of the file ends, in the pose."""
    key = {}; w = np.array([key.setdefault(tuple(np.round(v.co, 5)), len(key)) for v in f.body.data.vertices]); F = skin_faces(f); E = np.sort(np.concatenate([w[F[:, [0, 1]]], w[F[:, [1, 2]]], w[F[:, [2, 0]]]]), 1); u, n = np.unique(E, axis=0, return_counts=True); first = {}
    for i, x in enumerate(w): first.setdefault(x, i)
    return f.skinV[[first[x] for x in np.unique(u[n == 1])]]


def body_colour(f):
    """Skin colour at every point of the body, read from its picture."""
    me = f.body.data; im = bpy.data.images[f.id + "_hud"]; n = im.size[0]; a = np.empty(n * n * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(n, n, 4); slot = next(i for i, m in enumerate(me.materials) if "Skin" in m.name); uv = np.empty(len(me.loops) * 2); me.uv_layers["UVMap"].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2); C = np.zeros((len(me.vertices), 3)); k = np.zeros(len(C))
    for p in me.polygons:
        if p.material_index != slot: continue
        m = uv[list(p.loop_indices)].mean(0)
        for l, v in zip(p.loop_indices, p.vertices): x, y = np.clip(((uv[l] * .7 + m * .3) * n).astype(int), 0, n - 1); C[v] += a[y, x, :3]; k[v] += 1
    return C / np.maximum(k, 1)[:, None], k > 0


def unfold(f):
    """The boys' shoulders have a crumpled fold that a sleeve used to hide: its points are laid out again as a smooth continuation of the skin around them. Gives the points moved."""
    me = f.body.data; co = T.coords(me); key = {}; g = np.array([key.setdefault(tuple(np.round(p, 5)), len(key)) for p in co]); m = len(key); P = np.zeros((m, 3)); P[g] = co; F = g[skin_faces(f)]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]; N = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12); by = {}
    for i, t in enumerate(F.tolist()):
        for a, b in ((0, 1), (1, 2), (2, 0)): by.setdefault((min(t[a], t[b]), max(t[a], t[b])), []).append(i)
    nb = [set() for _ in range(m)]; rim = np.zeros(m, bool)
    for (a, b), t in by.items(): nb[a].add(b); nb[b].add(a); rim[[a, b]] |= len(t) == 1
    free = np.zeros(m, bool); mid = [np.array(f.arm.data.bones[b].head_local) for b in ("upperarm_l", "upperarm_r")]
    for j in mid:
        near = np.linalg.norm(P - j, axis=1) < .10; bad = {v for e, t in by.items() if len(t) == 2 and near[list(e)].all() and N[t[0]] @ N[t[1]] < .45 for v in e}; bad = [v for v in bad if not rim[v] and P[v, 2] > j[2] - .03]
        if not bad: continue
        d = np.linalg.norm(P[:, None] - P[bad][None], axis=2).min(1); free |= (d < .016) & near
    free &= ~rim & np.array([len(x) > 0 for x in nb]); ids = np.nonzero(free)[0]; print("UNFOLD", f.id, "points", len(ids))
    if not len(ids): return np.zeros(len(co), bool)
    ring = set(ids.tolist())
    for _ in range(2): ring |= {b for a in ring for b in nb[a]}
    ring = np.array(sorted(ring)); at = {v: i for i, v in enumerate(ring.tolist())}; core = set(ids.tolist()) | {b for a in ids.tolist() for b in nb[a]}; L = np.zeros((len(core), len(ring)))
    for r, v in enumerate(sorted(core)): L[r, at[v]] = 1; L[r, [at[b] for b in nb[v]]] = -1 / len(nb[v])
    fr = free[ring]; Q = P.copy(); Q[ring[fr]] = np.linalg.lstsq(L[:, fr], -L[:, ~fr] @ P[ring[~fr]], rcond=None)[0]; W = weights(f, f.body); U_ = np.zeros((m, W.shape[1])); U_[g] = W; U_[ring[fr]] = np.clip(np.linalg.lstsq(L[:, fr], -L[:, ~fr] @ U_[ring[~fr]], rcond=None)[0], 0, None); U_ /= np.maximum(U_.sum(1, keepdims=True), 1e-9)
    moved = free[g]; print("UNFOLD", f.id, "moved at most %.1f mm" % (1e3 * np.linalg.norm(Q - P, axis=1).max())); custom = me.has_custom_normals; old = np.array([c.vector[:] for c in me.corner_normals]) if custom else None; me.vertices.foreach_set("co", Q[g].ravel()); me.update()
    for i in np.nonzero(moved)[0].tolist():
        for k, b in enumerate(f.bones):
            vg = f.body.vertex_groups.get(b)
            if vg is None: continue
            w = float(U_[g[i], k]); vg.add([i], w, "REPLACE") if w > 1e-4 else vg.remove([i])
    if custom:
        n = np.cross(Q[F[:, 1]] - Q[F[:, 0]], Q[F[:, 2]] - Q[F[:, 0]]); vn = np.zeros((m, 3)); [np.add.at(vn, F[:, k], n) for k in range(3)]; vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12); lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", lv); touch = moved | np.isin(g, np.array(sorted(core))); old[touch[lv]] = vn[g[lv]][touch[lv]]; me.normals_split_custom_set(old.tolist())
    V = f.pose(T.coords(me), weights(f, f.body)); f.skinV = V; f.tree.V[: len(V)] = V; f.tree = T.Tree(f.tree.V, f.tree.T); return moved


def grain(me, slot, n, plan):
    """What makes the figure's skin look painted, at every texel: a tone of its own on each plane (a plane is known by its direction in the normal map) and a fine unevenness. Also gives the tangent axes."""
    P, N, M = S.raster(me, slot, n); ax = np.stack([S.tangent(me, slot, n, P, N, M, np.broadcast_to(np.eye(3)[k], P.shape)) for k in range(3)], -1)
    t = plan * 2 - 1; A = np.einsum("yxij,yxi->yxj", ax, t) - .2 * N; A /= np.maximum(np.linalg.norm(A, axis=2, keepdims=True), 1e-6); Q = A.astype(np.float64); p = P.astype(np.float64)
    m = (1 + .085 * (S.noise(Q + 3, 6.3, 5) - .5)) * (1 + .035 * (S.noise(p + 5, 28) - .5) + .03 * (S.noise(p + 5, 9, 2) - .5) + .03 * (S.noise(p + 5, 95, 3) - .5) + .025 * (S.noise(p + 5, 420, 4) - .5)); return np.where(M, m, 1)[..., None].astype(np.float32), P, N, M, ax


NAVEL = {"F_teen": 1.135, "M_teen": 1.160}                    # height in the rest pose, as on the adults


def navel(f, a, plan, P, M, ax):
    """The adults' painted navel, with a small hollow in the normal map."""
    x, z = P[..., 0], P[..., 2] - NAVEL[f.id]; on = M & (P[..., 1] < 0) & (np.hypot(x, z) < .03); shade = S.SKIN * [.80, .72, .68]
    for col, w in ((shade, .38 * np.exp(-((x / .012) ** 2 + ((z - .003) / .0065) ** 2))), (shade * .62, .82 * np.exp(-((x / .0050) ** 2 + (z / .0040) ** 2)))): w = (w * on)[..., None]; a[..., :3] = a[..., :3] * (1 - w) + col * w
    e = np.exp(-((x / .0075) ** 2 + (z / .0070) ** 2)) * on; g = np.stack([-x / .0075, np.zeros_like(x), -z / .0070], -1) * e[..., None] * .75; plan[..., :3] = np.clip(plan[..., :3] + np.einsum("yxij,yxj->yxi", ax, g) * [.5, .5, 0], 0, 1); print("NAVEL", f.id, "texels", int(on.sum()), "in the pose z %.3f" % f.skinV[np.argmin(np.linalg.norm(T.coords(f.body.data) - [0, P[on][:, 1].mean() if on.any() else 0, NAVEL[f.id]], axis=1)), 2])


def level(plan, most=.26):
    """A plane that leans far more than its neighbours reads as a dark cut in bare skin."""
    t = plan * 2 - 1; r = np.hypot(t[..., 0], t[..., 1]); k = np.minimum(1, most / np.maximum(r, 1e-6)); t[..., :2] *= k[..., None]; t[..., 2] = np.sqrt(np.maximum(1 - (t[..., :2] ** 2).sum(-1), 0)); return t * .5 + .5


def pixels(im): n = im.size[0]; a = np.empty(n * n * 4, np.float32); im.pixels.foreach_get(a); return a.reshape(n, n, 4)


def calm(f, also=None):
    """Shadows and patches drawn along the edges of the base suit are evened out in the skin next to it, or they stay as marks when the suit is off. The planes and the tone of each plane are kept."""
    me = f.body.data; C, on = body_colour(f); d = bpy.data.objects[f.id + "_Drakt"]; _, k, D = T.Tree(posed(f, d), T.tris_of(d.data)).near(f.skinV, .08); w = (1 - T.smooth(.022, .062, np.abs(D))) * (k >= 0) * on * (1 - T.smooth(.35, .6, f.headw[: len(on)])); w = np.maximum(w, also * on) if also is not None else w; key = {}; g = np.array([key.setdefault(tuple(np.round(p, 5)), len(key)) for p in T.coords(me)]); m = len(key); val = np.zeros((m, 3)); c = np.zeros(m); np.add.at(val, g[on], C[on]); np.add.at(c, g[on], 1); val /= np.maximum(c, 1)[:, None]; F = g[skin_faces(f)]; u = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0); n = np.maximum(np.bincount(u.ravel(), minlength=m), 1)[:, None]
    for _ in range(40): A = np.zeros_like(val); np.add.at(A, u[:, 0], val[u[:, 1]]); np.add.at(A, u[:, 1], val[u[:, 0]]); val = val * .4 + A / n * .6
    f.tint = C * (1 - w[:, None]) + val[g] * w[:, None]; slot = next(i for i, x in enumerate(me.materials) if "Skin" in x.name); me.uv_layers.active = me.uv_layers["UVMap"]; hud, plan = (bpy.data.images[f.id + x] for x in ("_hud", "_plan")); a, b = pixels(hud), pixels(plan); n_ = len(a); M = S.raster(me, slot, n_)[2]; wide = lambda v: S.dilate(S.raster_attr(me, slot, n_, v)[0], M, 6)
    trunk = np.linalg.norm(T.coords(me)[:, [0]], axis=1) < .24; trunk &= (T.coords(me)[:, 2] > 1.0) & (f.headw[: len(on)] < .97); W = wide(np.repeat(np.maximum(w, trunk)[:, None], 3, 1)); b[..., :3] = b[..., :3] * (1 - W) + level(b[..., :3]) * W
    if also is not None: W = wide(np.repeat(also[:, None].astype(float), 3, 1)); b[..., :3] = b[..., :3] * (1 - W) + np.array((.5, .5, 1.0)) * W
    gr, P, N, M, ax = grain(me, slot, n_, b[..., :3])
    W = wide(np.repeat(w[:, None], 3, 1)); a[..., :3] = a[..., :3] * (1 - W) + wide(val[g]) * S.dilate(gr, M, 6) * W
    if f.id in NAVEL: navel(f, a, b, P, M, ax)
    for im, x in ((hud, a), (plan, b)): im.pixels.foreach_set(np.clip(x, 0, 1).astype(np.float32).ravel()); im.update(); im.pack()
    print("CALM", f.id, "points", int((w > .5).sum()))


def colour(f, o):
    """The body's picture is empty where the base suit sat, so new skin gets pictures of its own, laid out as the body's: the colour of the skin around it carried in smoothly, and the body's own planes."""
    C = f.tint; _, on = body_colour(f); me = o.data; P = posed(f, o); ids = np.nonzero(on)[0]; tree = KDTree(len(ids))
    for i in ids: tree.insert(f.skinV[i], int(i))
    tree.balance(); key = {}; w = np.array([key.setdefault(tuple(np.round(p, 5)), len(key)) for p in T.coords(me)]); m = len(key); val = np.zeros((m, 3)); known = np.zeros(m, bool); F = w[T.tris_of(me)]; u = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0); u = u[u[:, 0] != u[:, 1]]
    for i, p in enumerate(P):
        near = [j for _, j, d in tree.find_n(p, 4) if d < .003]
        if near: val[w[i]] = np.mean(C[near], 0); known[w[i]] = True
    A = np.zeros((m, m)); np.add.at(A, (u[:, 0], u[:, 1]), -1.0); np.add.at(A, (u[:, 1], u[:, 0]), -1.0); A[np.arange(m), np.arange(m)] = -A.sum(1) + 1e-6; mean = val[known].mean(0); A[known] = 0; A[known, known] = 1; val = np.linalg.solve(A, np.where(known[:, None], val, mean * 1e-6)); print("COLOUR", o.name, "points", m, "known", int(known.sum()), val.min(0).round(2), val.max(0).round(2))
    me.uv_layers.active = me.uv_layers["UVMap"]; raw = level(profil.RAW[f.id]).astype(np.float32); n = len(raw); gr, _, _, M, _ = grain(me, 0, n, raw); D = S.dilate(S.raster_attr(me, 0, n, val[w])[0] * gr, M, 8); full = S.dilate(M[..., None].astype(np.float32), M, 8)[..., 0] > 0; D[~full] = mean; B = np.where(full[..., None], S.dilate(raw, M, 8), (.5, .5, 1.0)); ys, xs = np.nonzero(full); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    uv = np.empty(len(me.loops) * 2); me.uv_layers["UVMap"].data.foreach_get("uv", uv); uv = (uv.reshape(-1, 2) * n - [x0, y0]) / [x1 - x0, y1 - y0]; me.uv_layers["UVMap"].data.foreach_set("uv", uv.ravel()); im = S.image(o.name, D[y0:y1, x0:x1]); pl = S.image(o.name + "_plan", B[y0:y1, x0:x1], False); print("PICTURE", o.name, im.size[:]); mat = me.materials[0].copy(); mat.name = "M_Skin_" + o.name; me.materials[0] = mat
    for t in mat.node_tree.nodes:
        if t.type == "TEX_IMAGE" and t.image: t.image = pl if t.image.name.endswith("_plan") else im


def thighs(f, hem):
    """Skin from the edge the file has up to just inside the shortest shorts of the figure."""
    top = hem + .028 * f.q; return skin(f, "Larhud", lambda P: top - P[:, 2])


def skin(f, name, keep):
    """The part of the old suit's surface where keep > 0, as skin: laid 4 mm further in, without what the file already has."""
    o = part(f, "Drakt", name, keep); me = o.data; n = np.empty(len(me.vertices) * 3); me.attributes["lyft"].data.foreach_get("vector", n); n = n.reshape(-1, 3); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    me.vertices.foreach_set("co", (T.coords(me) - n * .004).ravel()); me.update(); have = T.Tree(T.coords(f.body.data), skin_faces(f)); bm = bmesh.new(); bm.from_mesh(me); C = np.array([x.calc_center_median()[:] for x in bm.faces]); _, F, D = have.near(C, .05); on = (F >= 0) & (np.abs(D) < 5e-4)
    print("SKIN", f.id, name, "faces", len(C), "already skin", int(on.sum()), "gap of the overlap %.5f" % np.median(np.abs(D[F >= 0])))
    bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(on)[0]], context="FACES"); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"); bm.to_mesh(me); bm.free()
    me.materials.clear(); me.materials.append(next(m for m in f.body.data.materials if "Skin" in m.name)); me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), np.int32)); me.uv_layers.active = me.uv_layers["UVMap"]; me.uv_layers["UVMap"].active_render = True
    for m in [m for m in o.modifiers if m.type == "SOLIDIFY"]: o.modifiers.remove(m)
    n = np.empty(len(me.vertices) * 3); me.attributes["lyft"].data.foreach_get("vector", n); me.shade_smooth(); colour(f, o); me = o.data; n = np.empty(len(me.vertices) * 3); me.attributes["lyft"].data.foreach_get("vector", n); n = n.reshape(-1, 3); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); b = f.body.data; cn = np.zeros((len(b.vertices), 3)); lv = np.empty(len(b.loops), np.int32); b.loops.foreach_get("vertex_index", lv); np.add.at(cn, lv, np.array([c.vector[:] for c in b.corner_normals])); k = np.unique(skin_faces(f)); t = KDTree(len(k)); co = T.coords(b); [t.insert(co[i], int(i)) for i in k]; t.balance()
    for i, p in enumerate(T.coords(me)):                                                  # along the seam the light must fall as on the body
        j = [j for _, j, r in t.find_n(p, 4) if r < 6e-4]
        if j: s = cn[j].sum(0); n[i] = s / max(np.linalg.norm(s), 1e-9)
    me.normals_split_custom_set_from_vertices(n.tolist()); return o


def covered(f, parts):
    """Every point of the old one-piece suit must have either a base garment or skin at it."""
    d = bpy.data.objects[f.id + "_Drakt"]; n = np.empty(len(d.data.vertices) * 3); d.data.attributes["lyft"].data.foreach_get("vector", n); n = n.reshape(-1, 3); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); co = T.coords(d.data); W = weights(f, d); F = T.tris_of(d.data, lambda p: True); ok = np.zeros(len(F), bool)
    for V, X, lift in [(posed(f, o), T.tris_of(o.data, lambda p: True), 0 if "Larhud" in o.name else .003 if "horts" in o.name else .004) for o in parts] + [(f.skinV, skin_faces(f), 0)]:
        C = f.pose(co - n * (.004 - lift), W)[F].mean(1); _, k, D = T.Tree(V, X).near(C, .02); ok |= (k >= 0) & (np.abs(D) < .0012)
    return int((~ok).sum()), len(F)


def split(f):
    """Makes the short parts of a teen; a child wears the long ones. Stops if a combination would leave a hole."""
    calm(f, unfold(f) if f.id in ("M_child", "M_teen") else None); g = lambda n: bpy.data.objects[f.id + "_" + n]; new = {}; long = posed(f, g("Innershorts"))[:, 2].min()
    if not f.id.endswith("teen"): new = dict(hud=thighs(f, long))
    if f.id.endswith("teen"):
        E = edges_of_skin(f); up = E[(E[:, 2] > f.waist + .02 * f.q) & (E[:, 2] < f.neck["z"] - .12 * f.q)][:, 2].min() - .014 * f.q; hem = f.crotch - SHORT * f.q
        new = dict(topp=part(f, "Linne", "Kort_topp", lambda P: P[:, 2] - up), shorts=part(f, "Innershorts", "Korta_shorts", lambda P: P[:, 2] - hem), hud=thighs(f, hem)); print("SPLIT", f.id, "crotch %.3f, long shorts end %.3f, short %.3f; short top ends %.3f" % (f.crotch, long, hem, up))
    for t in ["Linne"] + (["Kort_topp"] if "topp" in new else []):
        for s in [["Innershorts", "Larhud"]] + ([["Korta_shorts", "Larhud"]] if "shorts" in new else []):
            bad, n = covered(f, [g(x) for x in [t] + s]); print("COVER", f.id, t, s[0], "open points", bad, "of", n)
            if bad: raise SystemExit("STOP: %s is not covered by %s and %s" % (f.id, t, s[0]))
    return new
