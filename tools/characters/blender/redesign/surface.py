"""Skin, eyes and brows. Everything is painted from the figure's own rest-pose positions, so no garment can leave a mark in the skin."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import geometry as G

SKIN = np.array([.765, .588, .462]); LIP = np.array([.665, .405, .345]); LINE = np.array([.36, .20, .15])


def raster(me, slot, size):
    """Per texel: rest position and vertex normal, for the faces of one material slot."""
    co = G.coords(me); no = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("normal", no); no = no.reshape(-1, 3)
    uv = np.empty(len(me.loops) * 2); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2) * size - .5
    P = np.zeros((size, size, 3), np.float32); N = np.zeros((size, size, 3), np.float32); M = np.zeros((size, size), bool)
    for p in me.polygons:
        if p.material_index != slot: continue
        li = list(p.loop_indices); vi = list(p.vertices)
        for k in range(1, len(li) - 1):
            t = uv[[li[0], li[k], li[k + 1]]]; v = [vi[0], vi[k], vi[k + 1]]
            x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0); x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 2, size)
            if x1 <= x0 or y1 <= y0: continue
            d = (t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (t[1, 1] - t[0, 1])
            if abs(d) < 1e-9: continue
            X, Y = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1)); a = ((t[1, 0] - X) * (t[2, 1] - Y) - (t[2, 0] - X) * (t[1, 1] - Y)) / d; b = ((t[2, 0] - X) * (t[0, 1] - Y) - (t[0, 0] - X) * (t[2, 1] - Y)) / d; c = 1 - a - b
            m = (a > -.02) & (b > -.02) & (c > -.02); w = np.stack([a[m], b[m], c[m]], 1); yy, xx = Y[m], X[m]
            P[yy, xx] = w @ co[v]; N[yy, xx] = w @ no[v]; M[yy, xx] = True
    N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-6)
    return P, N, M


def dilate(img, M, n=10):
    img = img.copy(); M = M.copy()
    for _ in range(n):
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            s = np.roll(M, (dy, dx), (0, 1)) & ~M; img[s] = np.roll(img, (dy, dx), (0, 1))[s]; M |= s
    return img


def image(name, a, color=True):
    h, w = a.shape[:2]; i = bpy.data.images.new(name, w, h, alpha=False); i.colorspace_settings.name = "sRGB" if color else "Non-Color"
    i.pixels.foreach_set(np.dstack([np.clip(a, 0, 1), np.ones((h, w))]).astype(np.float32).ravel()); i.pack(); return i


def noise(P, f, seed=0):
    """Smooth value noise in 3D."""
    q = P * f; i = np.floor(q).astype(np.int64); t = q - i; t = t * t * (3 - 2 * t); out = 0
    def h(x, y, z):
        n = (x * 374761393 + y * 668265263 + z * 2147483647 + seed * 1274126177) & 0xffffffff; n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff; return ((n ^ (n >> 16)) & 0xffff) / 65535.0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                out = out + h(i[..., 0] + a, i[..., 1] + b, i[..., 2] + c) * (t[..., 0] if a else 1 - t[..., 0]) * (t[..., 1] if b else 1 - t[..., 1]) * (t[..., 2] if c else 1 - t[..., 2])
    return out


def proxy(F, body_tris, head_tris):
    """A low-poly twin of the figure: its planes are baked into the normal map, straight-edged whatever the mesh underneath does."""
    out = []
    for part, tris in (("k", body_tris), ("h", head_tris)):
        o = F["body"].copy(); o.data = F["body"].data.copy(); o.modifiers.clear(); o.parent = None; o.matrix_world.identity(); bpy.context.scene.collection.objects.link(o)
        bm = bmesh.new(); bm.from_mesh(o.data); si = len(o.data.materials) - 1; z = F["H"].s["menton"] - .02
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index != si or ((f.calc_center_median().z > z and abs(f.calc_center_median().x) < .14) != (part == "h"))], context="FACES")
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5); n = len(bm.faces); bm.to_mesh(o.data); bm.free()
        d = o.modifiers.new("d", "DECIMATE"); d.ratio = min(1, tris / n); d.use_symmetry = True; d.symmetry_axis = "X"
        dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); bpy.data.objects.remove(o)
        c = G.coords(me); T = [tuple(p.vertices) for p in me.polygons]; nn = np.array([p.normal[:] for p in me.polygons]); out.append((BVHTree.FromPolygons([Vector(v) for v in c], T), nn))
    return out


def bake(F, P, N, M, body_tris=1500, head_tris=900):
    """Normal of the plane under every texel, in the mesh's tangent space, and a faint tone per plane."""
    size = len(P); ys, xs = np.nonzero(M); pts = P[ys, xs]; (tb, nb), (th, nh) = proxy(F, body_tris, head_tris); zh = F["H"].s["menton"] - .02
    PN = N[ys, xs].copy(); tone = np.zeros(len(pts), np.float32); rng = np.random.default_rng(5); rb, rh = rng.random(len(nb)), rng.random(len(nh)); nv = N[ys, xs]
    for i in range(len(pts)):
        p = pts[i]; hd = p[2] > zh and abs(p[0]) < .14; r = (th if hd else tb).find_nearest(p, .03)
        if r[0] is None: continue
        n = (nh if hd else nb)[r[2]]
        if n @ nv[i] > .35: PN[i] = n; tone[i] = (rh if hd else rb)[r[2]] - .5
    A = np.zeros_like(N); A[ys, xs] = PN; T = np.zeros((size, size), np.float32); T[ys, xs] = tone; return A, T


def tangent(me, slot, size, P, N, M, A):
    """Object-space normals to tangent space (T along u, B along v, on the smooth surface)."""
    du = np.zeros_like(P); dv = np.zeros_like(P); co = G.coords(me); uv = np.empty(len(me.loops) * 2); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    n = len(me.vertices); Tv = np.zeros((n, 3)); Bv = np.zeros((n, 3))
    for p in me.polygons:
        if p.material_index != slot: continue
        l = list(p.loop_indices)[:3]; v = list(p.vertices)[:3]; e1, e2 = co[v[1]] - co[v[0]], co[v[2]] - co[v[0]]; a, b = uv[l[1]] - uv[l[0]], uv[l[2]] - uv[l[0]]; d = a[0] * b[1] - a[1] * b[0]
        if abs(d) < 1e-12: continue
        s = np.sign(d); Tv[v] += (e1 * b[1] - e2 * a[1]) * s; Bv[v] += (e2 * a[0] - e1 * b[0]) * s
    old = me.vertices; tmpT, _, _ = raster_attr(me, slot, size, Tv); tmpB, _, _ = raster_attr(me, slot, size, Bv)
    T = tmpT - N * (tmpT * N).sum(2, keepdims=True); T /= np.maximum(np.linalg.norm(T, axis=2, keepdims=True), 1e-9); B = np.cross(N, T); B *= np.sign((B * tmpB).sum(2, keepdims=True) + 1e-12)
    out = np.stack([(A * T).sum(2), (A * B).sum(2), (A * N).sum(2)], 2); out[~M] = (0, 0, 1); return out


def raster_attr(me, slot, size, val):
    uv = np.empty(len(me.loops) * 2); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2) * size - .5; O = np.zeros((size, size, 3), np.float32)
    for p in me.polygons:
        if p.material_index != slot: continue
        L, V = list(p.loop_indices), list(p.vertices)
        for k in range(1, len(L) - 1):
            v = [V[0], V[k], V[k + 1]]; t = uv[[L[0], L[k], L[k + 1]]]; x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0); x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 2, size)
            d = (t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (t[1, 1] - t[0, 1])
            if abs(d) < 1e-9 or x1 <= x0 or y1 <= y0: continue
            X, Y = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1)); a = ((t[1, 0] - X) * (t[2, 1] - Y) - (t[2, 0] - X) * (t[1, 1] - Y)) / d; b = ((t[2, 0] - X) * (t[0, 1] - Y) - (t[0, 0] - X) * (t[2, 1] - Y)) / d; c = 1 - a - b; m = (a > -.02) & (b > -.02) & (c > -.02)
            O[Y[m], X[m]] = np.stack([a[m], b[m], c[m]], 1) @ val[v]
    return O, None, None


def segdist(x, z, pts):
    """Distance to a polyline in the front view and the position along it (0..1)."""
    pts = np.array(pts, float); d = np.full(x.shape, 9.0); at = np.zeros(x.shape); n = len(pts) - 1
    for i in range(n):
        a, b = pts[i], pts[i + 1]; e = b - a; t = np.clip(((x - a[0]) * e[0] + (z - a[1]) * e[1]) / (e @ e), 0, 1); q = np.hypot(x - a[0] - t * e[0], z - a[1] - t * e[1]); s = q < d; d[s] = q[s]; at[s] = ((i + t) / n)[s]
    return d, at


def paint(F, P, N, M, tone, opt):
    H = F["H"]; u = H.u; Z = H.Z; f = H.f; st = F["cfg"]["stage"]; male = F["id"][0] == "M"
    x, y, z = P[..., 0], P[..., 1], P[..., 2]; ax = np.abs(x); C = np.tile(SKIN * opt.get("tone", 1.0), (*x.shape, 1)).astype(np.float32); face = (z > H.s["menton"] - .02) & (ax < .12); front = face & (y < 0)

    def mix(col, a):
        nonlocal C
        a = np.clip(a, 0, 1)[..., None]; C = C * (1 - a) + np.asarray(col) * a
    S = G.smooth; g = lambda cx, cz, rx, rz: np.exp(-(((ax - cx) / rx) ** 2 + ((z - cz) / rz) ** 2)); red = np.array([.77, .47, .37]); shade = SKIN * [.80, .72, .68]
    C *= (1 + .035 * (noise(P, 28) - .5) + .03 * (noise(P, 9, 2) - .5))[..., None]
    C *= (1 + opt.get("tone_amt", .07) * tone * (1 - .45 * face))[..., None]
    if F.get("plain"): return C                            # the colours come from the board (likeness.paint)
    # warm places: cheeks, nose, ears, fingers, toes, elbows and knees
    ex, ez = H.eye[0], H.eye[2]; nz = Z(f["nose"][0]); mz = Z(f["mouth"][0]); mw = f["mouth"][1] * u; mh = f["mouth"][2] * u
    mix(red, .30 * opt.get("blush", 1) * g(ex + .008, nz - .001, .020, .014) * front); mix(red, .34 * g(0, nz, .013, .011) * front); mix(red, .42 * face * S(.075, .092, ax))
    mix(red, .16 * S(.60, .72, ax) + .22 * S(.045, .0, z) * (y < -.02))
    knee = np.exp(-(((z - .535) / .035) ** 2 + ((ax - .112) / .04) ** 2)) * (y < .03); mix(SKIN * [1.05, 1.05, 1.04], .5 * knee)
    # sockets and lids: a soft shadow above the lid, a fine lash line, a hint below
    d = np.hypot((ax - ex) / 1.25, z - ez); e = np.abs(np.stack([ax - ex, z - ez])); ew, eh = f["eye"][2] * u / 2, f["eye"][3] * u / 2
    crease, t = segdist(ax, z, [(ex - ew * 1.05, ez + eh * .35), (ex - ew * .3, ez + eh * 1 + .0042), (ex + ew * .4, ez + eh + .0040), (ex + ew * 1.12, ez + eh * .3)])
    mix(shade * .88, opt.get("crease", .75) * np.exp(-(crease / .0014) ** 2) * front); mix(shade, opt.get("socket", .40) * np.exp(-((ax - ex) / (ew * 1.2)) ** 2 - ((z - ez - eh - .004) / .005) ** 2) * front)
    lower, _ = segdist(ax, z, [(ex - ew, ez - eh * .5), (ex, ez - eh - .0045), (ex + ew, ez - eh * .7 - .001)]); mix(shade * .95, opt.get("bags", .25) * np.exp(-(lower / .0017) ** 2) * front)
    ball = np.sqrt(np.minimum(*[((P - F["rim"][q]) ** 2).sum(2) for q in (1, -1)])); R = H.R * H.k; rim = np.exp(-((ball - R - .0006) / .0011) ** 2) * front; mix(LINE * .62, .92 * rim * (z > ez - .001)); mix(LINE * 1.35, .55 * rim * (z <= ez - .001))
    # nose: wings and nostrils
    nb = Z(f["nose"][1]); nw = f["nose"][2] * u; mix(LINE * .75, opt.get("nostril", .85) * np.exp(-(((ax - nw * .46) / .0036) ** 2 + ((z - nb - .0008) / .0021) ** 2)) * front * (N[..., 2] < .45))
    wing, _ = segdist(ax, z, [(nw * .80, nz + .004), (nw * 1.08, nb + .005), (nw * .92, nb + .0005)]); mix(shade * .85, .45 * np.exp(-(wing / .0014) ** 2) * front); mix(shade, .30 * g(0, nb - .002, nw, .003) * front)
    # lips
    dr = f["droop"] * u; line = mz - dr * (ax / mw) ** 2 + opt.get("bow", 0) * u * (np.exp(-((ax / mw - .30) / .20) ** 2) - .5 * np.exp(-(ax / mw / .14) ** 2)); s = np.clip(ax / mw, 0, 1); up = mh * (1 - s ** 2.2) * (1 - .22 * np.exp(-(ax / .0032) ** 2)) * .95; lo = mh * 1.25 * (1 - s ** 2.4)
    a = S(up + .0006, up - .0006, z - line) * S(-lo - .0008, -lo + .0006, z - line) * (ax < mw) * front; mix(LIP * opt.get("lip", 1), .66 * a); mix(LIP * .86, .40 * a * (z > line))
    mix(LINE * .8, .85 * np.exp(-((z - line) / .00085) ** 2) * S(mw * 1.10, mw * .98, ax) * front); mix(shade * .92, .35 * np.exp(-((z - line + lo + .0022) / .0019) ** 2) * S(mw * .75, mw * .4, ax) * front)
    # brows have a painted shadow under the modelled hair
    bl, _ = segdist(ax, z, H.brow); mix(np.array(opt["brow"]), .45 * np.exp(-(bl / (H.brow_t * .42)) ** 4) * front * S(H.brow[2][0] - .003, H.brow[2][0] - .012, ax))
    rng = np.random.default_rng(11)
    if opt.get("freckles"):
        for _ in range(opt["freckles"]):
            fx, fz, r = rng.normal(ex + .003, .011) * rng.choice((-1, 1)), rng.normal(nz + .005, .0055), rng.uniform(.0005, .00115); mix([.62, .36, .25], .62 * np.exp(-(((x - fx) ** 2 + (z - fz) ** 2) / r ** 2)) * front)
    if opt.get("stubble"):
        top = np.interp(ax, [0, .018, .036, .052, .066, .075], [nb - .004, nb - .006, mz + .004, mz + .012, ez - .020, ez - .006]); jaw = S(top + .003, top - .005, z) * S(H.s["menton"] - .016, H.s["menton"] - .001, z + np.clip(-y - .02, 0, .1) * .3) * S(.034, .016, y) * S(.0745, .071, ax); jaw = jaw * (1 - a) * (1 - .7 * g(0, mz - mh * 2.2, .006, .003)) * face
        mix([.47, .375, .30], opt["stubble"] * jaw * (.75 + .5 * noise(P, 900, 4))); 
    lines = []
    if st == "elder":
        for k, w in ((.030, 1.), (.0375, .8), (.045, .6)): lines.append(([(0, Z(f["brow"][1]) + k * .75), (.018, Z(f["brow"][1]) + k * .75 + .002), (.036, Z(f["brow"][1]) + k * .75 - .001)], .0011, .42 * w))
        lines += [([(.0065, ez + .004), (.007, ez + .017)], .0011, .5), ([(ex + ew * 1.15, ez + .001), (ex + ew * 1.6, ez + .006)], .0009, .4), ([(ex + ew * 1.15, ez - .002), (ex + ew * 1.65, ez - .003)], .0009, .4), ([(ex + ew * 1.1, ez - .005), (ex + ew * 1.55, ez - .011)], .0009, .35),
                  ([(ex - ew, ez - eh - .003), (ex, ez - eh - .0095), (ex + ew, ez - eh - .006)], .0012, .45), ([(mw * .5, mz + .011), (mw * .56, mz + .004)], .0008, .22), ([(mw * 1.06, mz - .003), (mw * 1.18, mz - .012), (mw * 1.12, mz - .020)], .0014, .5)]
    if st in ("elder", "adult"):
        k = 1 if st == "elder" else .42; lines.append(([(nw * 1.12, nb + .008), (nw * 1.12 + (mw - nw) * .62, mz + .012), (mw * 1.18, mz + .001), (mw * 1.26, mz - .006)], .0016, .62 * k))
    for pts, r, al in lines:
        r = r * 1.55; q, t = segdist(ax, z, pts); mix(shade * .80, al * np.exp(-(q / r) ** 2) * front * (.55 + .45 * np.sin(np.clip(t, .08, .92) * math.pi))); mix(SKIN * 1.07, al * .35 * np.exp(-((q - r * 2.2) / r) ** 2) * front)
    if male and st in ("adult", "elder"):
        B = F["marks"]; mix([.60, .37, .29], .75 * S(.0135, .010, np.sqrt((ax - B[0]) ** 2 + (z - B[1]) ** 2)) * (y < 0))
    if st in ("adult", "elder"):
        nv = F["navel"]; mix(shade * .62, .85 * np.exp(-((x / .0050) ** 2 + ((z - nv) / .0036) ** 2)) * (y < 0)); mix(shade, .35 * np.exp(-((x / .012) ** 2 + ((z - nv - .003) / .006) ** 2)) * (y < 0))
    # soft shadow under the jaw
    if "ear" in opt:                                       # the hollow of the ear
        C *= (1 + .10 * S(H.s["menton"] - .002, H.s["menton"] + .006, z) * S(ez + .05, ez - .01, z) * front)[..., None]          # young skin stays light where the face turns down
        eo, et, eb = f["ear"]; cx = (f["half"][0] * .45 + eo * .55) * u; cz = Z(et + (eb - et) * .48); rx, rz = (eo - f["half"][0]) * .34 * u, (eb - et) * .30 * u; q = np.hypot((ax - cx) / rx, (z - cz) / rz); mix(shade * .78, opt["ear"] * S(1.15, .45, q) * face * (N[..., 1] < .1))
        mix(shade * .84, .65 * S(H.s["menton"] + .001, H.s["menton"] - .006, z) * S(H.s["neck"] - .09, H.s["neck"] + .02, z) * S(.085, .06, ax) * (y < .05))
    mix(shade * .95, .55 * S(H.s["menton"] + .004, H.s["menton"] - .02, z) * S(H.s["neck"] - .03, H.s["neck"] + .01, z) * (ax < .07) * (y < .05))
    return C


def finish(F, opt, size=2048):
    """Bakes the planes, paints the skin and gives the figure its materials."""
    me = F["body"].data; slot = len(me.materials) - 1; P, N, M = raster(me, slot, size); A, T = bake(F, P, N, M, opt.get("tris", 1500), opt.get("head_tris", 800))
    H = F["H"]; x, y, z = P[..., 0], P[..., 1], P[..., 2]; ax = np.abs(x); face = z > H.s["menton"] - .02
    ex, ez = H.eye[0], H.eye[2]; mz = H.Z(H.f["mouth"][0]); keep = G.smooth(.012, .024, np.hypot((ax - ex) * .8, z - ez)) * G.smooth(.010, .022, np.hypot(ax * .5, z - mz)) * G.smooth(.012, .022, np.hypot(ax, z - H.Z(H.f["nose"][1]))) * G.smooth(.080, .072, ax)
    st = opt.get("plane", .8); w = np.where(face & (y < .02), st * opt.get("face_plane", .6) * keep, st); w *= 1 - .75 * (G.smooth(.60, .66, ax) + G.smooth(.10, .05, z)).clip(0, 1); w = np.where(M, w, 0)[..., None]
    A = N * (1 - w) + A * w; A /= np.maximum(np.linalg.norm(A, axis=2, keepdims=True), 1e-6); tn = tangent(me, slot, size, P, N, M, A); C = paint(F, P, N, M, T, opt)
    col = image(F["id"] + "_hud", dilate(C, M)); nrm = image(F["id"] + "_plan", dilate(tn * .5 + .5, M), False)
    m = bpy.data.materials.new("M_Skin_" + F["id"]); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .72; b.inputs["Specular IOR Level"].default_value = .22
    b.inputs["Subsurface Weight"].default_value = .06; b.inputs["Subsurface Radius"].default_value = (.012, .005, .003); b.inputs["Subsurface Scale"].default_value = 1.0
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = col; t.location = (-600, 200); nt.links.new(t.outputs[0], b.inputs["Base Color"]); t2 = nt.nodes.new("ShaderNodeTexImage"); t2.image = nrm; t2.location = (-800, -200); nm = nt.nodes.new("ShaderNodeNormalMap"); nm.location = (-300, -200); nm.uv_map = me.uv_layers.active.name; nt.links.new(t2.outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], b.inputs["Normal"])
    me.materials[slot] = m; F["plan"] = nrm; F["uv"] = me.uv_layers.active.name
    # eyes
    es = [i for i, q in enumerate(me.materials) if q and q.name.startswith("M_Eyes")][0]; P, N, M = raster(me, es, 512); ct = np.where((P[..., 0] > 0)[..., None], F["rim"][1], F["rim"][-1]); v = P - ct; r = np.hypot(v[..., 0], v[..., 2]); ir = H.f["iris"] * H.u
    c = np.tile([.80, .76, .72], (512, 512, 1)); S = G.smooth
    c = c * (1 - .16 * S(ir, ir * 2.2, r))[..., None]; iris = np.array(opt.get("iris", [.27, .165, .105])); a = S(ir + .0004, ir - .0004, r)[..., None]; ic = iris * (1 + opt.get("glow", .75) * S(.35, .85, r / ir) * (v[..., 2] < 0) + .12 * S(.3, .8, r / ir))[..., None]; ic = ic * (1 - .60 * S(.78, 1.0, r / ir))[..., None]; c = c * (1 - a) + ic * a
    c *= (1 - S(ir * .46 + .0003, ir * .46 - .0003, r) * .93)[..., None]; sh = S(ir * .15, ir * .95, v[..., 2])[..., None]; c *= 1 - .45 * sh; hl = S(ir * .21, ir * .14, np.hypot((v[..., 0] + ir * .32 if "glow" in opt else np.abs(v[..., 0]) - ir * .32), v[..., 2] - ir * .36))[..., None]; c = c * (1 - hl * .8) + .92 * hl * .8
    if F.get("plain"): c[:] = (.46, .39, .34)
    front = v[..., 1] < 0; c[~front] = (.8, .76, .72); m = bpy.data.materials.new("M_Eyes_" + F["id"]); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .55 if "glow" in opt else .28; b.inputs["Specular IOR Level"].default_value = .08 if F.get("plain") else .12 if "glow" in opt else .35; t = nt.nodes.new("ShaderNodeTexImage"); t.image = image(F["id"] + "_ogon", dilate(c, M)); nt.links.new(t.outputs[0], b.inputs["Base Color"]); me.materials[es] = m


def matte(name, srgb, rough=.8, plan=None, uv=None, strength=1.0):
    m = bpy.data.materials.get(name)
    if m: return m
    lin = [(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for c in srgb]; m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*lin, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = .2; m.diffuse_color = (*lin, 1)
    if plan:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = plan; n = nt.nodes.new("ShaderNodeNormalMap"); n.uv_map = uv; n.inputs["Strength"].default_value = strength; nt.links.new(t.outputs[0], n.inputs["Color"]); nt.links.new(n.outputs[0], b.inputs["Normal"])
    return m


def bind(F, o, bone="Head"):
    g = o.vertex_groups.new(name=bone); g.add(range(len(o.data.vertices)), 1.0, "REPLACE"); m = o.modifiers.new("Armature", "ARMATURE"); m.object = F["arm"]; o.parent = F["arm"]


def skin_tree(F):
    me = F["body"].data; si = len(me.materials) - 1; return BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons if p.material_index == si])


def brows(F, rgb, col):
    """Two beveled strips laid on the brow ridge: full at the inner end, tapering outwards."""
    T = skin_tree(F); H = F["H"]; (x0, z0), (x1, z1), (x2, z2) = H.brow; n = 8; V = []; Q = []
    for sx in (1, -1):
        base = len(V)
        for i in range(n):
            t = i / (n - 1); a = (1 - t) ** 2; b = 2 * t * (1 - t); c = t * t; cx = x0 * a + (2 * x1 - (x0 + x2) / 2) * b + x2 * c; cz = z0 * a + (2 * z1 - (z0 + z2) / 2) * b + z2 * c
            w = H.brow_t * .5 * (.80 if i == 0 else 1.0 if t < .5 else 1.0 - .72 * (t - .5) / .5)
            for dz, lift in ((w, .0006), (w * .35, .0030), (-w, .0010)):
                h = T.ray_cast(Vector((sx * cx, -.4, cz + dz)), Vector((0, 1, 0))); p = h[0] + h[1] * lift if h[0] else Vector((sx * cx, -.09, cz + dz)); V.append(p)
        for i in range(n - 1):
            for k in range(2):
                q = [base + i * 3 + k, base + i * 3 + k + 1, base + i * 3 + k + 4, base + i * 3 + k + 3]; Q.append(q[::-1] if sx < 0 else q)
        for i in (0, n - 1): q = [base + i * 3, base + i * 3 + 1, base + i * 3 + 2]; Q.append(q if (i == 0) == (sx < 0) else q[::-1])
    me = bpy.data.meshes.new(F["id"] + "_Bryn"); me.from_pydata([tuple(v) for v in V], [], Q); o = bpy.data.objects.new(F["id"] + "_Bryn", me); col.objects.link(o)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); me.materials.append(matte("M_Brows_" + F["id"], rgb)); bind(F, o); return o


BROWN = (.255, .175, .140); RED = (.40, .225, .145); GREY = (.56, .56, .565)
YOUNG = dict(crease=.45, socket=.12, nostril=.60, glow=.30, ear=.55, lip=1.07)
LOOK = {
 "F_baby": dict(brow=(.50, .335, .235), tone=1.02, blush=.8, face_plane=.35, plane=.6, bags=.10, tris=1100, head_tris=700, iris=(.15, .095, .065), **YOUNG, bow=3),
 "F_child": dict(brow=(.36, .225, .155), blush=.8, face_plane=.45, plane=.7, bags=.15, freckles=10, tris=1200, iris=(.20, .15, .12), **YOUNG, bow=2),
 "F_teen": dict(brow=(.245, .165, .13), blush=1.2, face_plane=.5, freckles=70, bags=.18, tris=1300),
 "F_adult": dict(brow=(.215, .15, .125), blush=1.0, face_plane=.75, bags=.45, tris=1400),
 "F_elder": dict(brow=(.47, .455, .45), blush=1.0, face_plane=.8, bags=.7, tris=1400, lip=.98),
 "M_baby": dict(brow=(.45, .30, .21), tone=1.02, blush=.8, face_plane=.35, plane=.6, bags=.10, tris=1100, head_tris=700, iris=(.15, .095, .065), **YOUNG, bow=3),
 "M_child": dict(brow=(.35, .215, .15), blush=.8, face_plane=.45, plane=.7, freckles=14, bags=.15, tris=1200, iris=(.22, .155, .115), **YOUNG, bow=2),
 "M_teen": dict(brow=(.225, .155, .125), blush=1.2, face_plane=.5, freckles=60, bags=.18, tris=1300),
 "M_adult": dict(brow=(.20, .145, .12), blush=.8, face_plane=.75, bags=.4, stubble=.62, tris=1400, lip=.95),
 "M_elder": dict(brow=(.54, .535, .53), blush=.9, face_plane=.8, bags=.7, tris=1400, lip=.95),
}
