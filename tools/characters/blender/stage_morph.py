"""The `young` shape key: a child's body and face on a prepared adult body (babies, toddlers, children, partly teens).

Run on the fitting source, which is saved back with the key (use the pipeline's Blender for that: a newer Blender writes a
file the older one cannot read; `--no-save` and `--save-as <copy.blend>` leave the source alone):
  blender -b --factory-startup authoring/characters/bodies/<id>/fitting.blend --python tools/characters/blender/stage_morph.py -- [--spec authoring/characters/bodies/<id>/young.json] [--no-save] [--save-as <copy.blend>]
prepare_body.py adds the same key with `--young [spec.json]`, and apply_stage_morph.py builds it in memory when the source
has none, so the shipped GLBs never depend on a saved key.

The runtime gives every life stage its proportions by bone scales (src/characters/modular/stageProportions.ts); that alone
leaves an adult's muscles, bust and face on a small figure. This key is the part bone scales cannot do:

- body: the skin is relaxed (Laplacian, welded over UV seams) so muscle definition, bust and glutes even out, then a soft
  layer is put back along the normals; hands and feet are left alone;
- face (space warps, so eyes, lids and brows move together): larger eyes, a smaller and shorter nose, a shorter lower face,
  a narrower jaw and a receding chin, fuller cheeks, a smaller mouth, a rounder forehead, thinner and more level brows.

The same builder makes the keys of the second builds (`--key build2 --spec .../build2.json`: an everyday body in place of
the hero's, pads may be negative to slim a region; `--key face2 --spec .../face2.json`: another, friendlier adult face). A
spec overrides DEFAULTS; `body` / `face` switch each half off, `relax` / `bust` / `seat` keep part of a relaxation.

The key is written at value 1 (child); the stage table drives it per stage. `apply_stage_morph.py` then carries it to the
shipped GLBs of the body and of every part that follows the skin.

Z up, the character faces -Y, rest pose, armature at the origin (as prepare_body.py leaves it).
"""
import bpy, json, os, sys
import numpy as np
from mathutils import Vector, kdtree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import morphs as M

KEY = "young"

DEFAULTS = {
    # master switches (a key may be body only or face only) and how much of each relaxation is kept (0..1)
    "body": 1.0, "face": 1.0, "relax": 1.0, "bust": 1.0, "seat": 1.0, "collar": 1.0,
    # relaxation: iterations of the masked Laplacian (rate 0.5); `chest` runs on top of `body` for the chest front only
    "body_iters": 36, "low_iters": 120, "chest_iters": 160, "chest_rate": 1.0, "seat_rate": 0.6, "head_rate": 0.0, "bust_core": 0.065, "bust_radius": 0.13, "neck_rate": 1.0,
    # soft layer put back along the normal after relaxing, metres per region (blended by skin weights, smoothed)
    "pad": {"belly": 0.010, "hips": 0.003, "chest": 0.002, "thigh_l": 0.004, "thigh_r": 0.004, "upperarm_l": 0.004,
            "upperarm_r": 0.004, "forearm_l": 0.003, "forearm_r": 0.003, "calf_l": 0.003, "calf_r": 0.003, "neck": 0.0},
    "pad_smooth": 8,
    "eye_scale": 1.2, "eye_core": 0.015, "eye_radius": 0.036,
    "nose_scale": 0.74, "nose_radius": 0.03, "nose_depth": 0.02, "nose_lift": 0.004,
    "face_shorten": 0.16, "jaw_narrow": 0.18, "chin_back": 0.002, "chin_scale": 0.86, "chin_radius": 0.03,
    "smile": 0.002, "brow_lift": 0.004, "brow_inner": 0.0025, "brow_thin": 0.6, "brow_level": 0.5,
    "cheek": 0.007, "cheek_radius": 0.04,
    "mouth_narrow": 0.06, "mouth_radius": 0.034,
    "forehead": 0.004, "forehead_radius": 0.055,
    # a small child's face on top (0 leaves these out): flatter nose bridge (metres), smaller ears held closer, a rounder
    # lower face at mouth height (share of the width), and the whole face set lower on the skull (metres)
    "bridge": 0.0, "ear_scale": 1.0, "ear_in": 0.0, "round": 0.0, "face_drop": 0.0, "lid_open": 0.0,
    # relaxing the face's own skin (iterations; 0 = off): the folds beside the mouth, the eye sockets and the cheekbones go,
    # the lids, lips, nostrils and ears keep their edges
    "face_smooth": 0,
    # a wider, rounder head (share of the width), and shorter outer lashes (share of the wing that stays)
    "head_wide": 0.0, "lash_wing": 1.0,
}


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def falloff(d, r):
    t = np.clip(d / r, 0.0, 1.0)
    return (1 - t * t) ** 2


def plateau(d, r0, r1):
    """1 inside r0, smoothly to 0 at r1."""
    return falloff(np.clip(d - r0, 0.0, None), r1 - r0)


# A child's face: every number is a size relative to the adult's, or metres. See child_head().
CHILD = {"low": 170, "seam": 400, "bags": 30, "spread": 0.026, "awake": 0.0025, "eye": 1.34, "eye_tall": 1.12, "eye_apart": 0.0, "eye_down": 0.004, "nose": 0.62, "nose_up": 0.0, "nose_in": 0.0,
         "mouth": 0.84, "mouth_up": 0.0, "smile": 0.0035, "shorten": 0.2, "wide": 0.08, "cheek": 0.006, "chin": 0.5, "forehead": 0.004,
         "brow_up": 0.004, "brow_thick": 0.6, "brow_len": 0.86, "brow_tilt": 0.0025, "lash_wing": 0.4, "ear": 0.86}


def child_head(K, co, is_skin, is_eye, is_brow, weld, first, relax_step, face_w, ear, H0, eye_c, nose, mouth, menton, rim):
    """The displacement of the head's vertices that makes it a child's.

    Pushing an adult's features about leaves pouches where the push fades out. So the face is taken apart instead: a smooth base
    head without any features (a shrink-free low pass of the skin), reshaped as a whole (wide, short lower face, full cheeks,
    small chin), and on it the eyes with their lids, the nose tip and the mouth, each moved and scaled as one piece and set
    flush with the base around it.
    """
    P = co[first]; eye_z = (eye_c[0][2] + eye_c[1][2]) / 2
    front = smoothstep(H0[1] + 0.03, H0[1] - 0.03, P[:, 1])
    rate = np.where(is_skin[first], face_w * (1 - ear) * front * smoothstep(eye_z + 0.075, eye_z + 0.035, P[:, 2]), 0.0)
    B = P.copy()
    for _ in range(K["low"]):
        B += (0.6 * rate)[:, None] * relax_step(B)
        B -= (0.615 * rate)[:, None] * relax_step(B)

    def shape(q):
        """The whole head's new form."""
        o = q.copy()
        fy = smoothstep(H0[1] + 0.045, H0[1] - 0.03, q[:, 1])
        ax = np.abs(q[:, 0] - H0[0]); sx = np.sign(q[:, 0] - H0[0])
        below = np.clip(eye_z - 0.006 - q[:, 2], 0, None)
        t = np.clip((mouth[2] + 0.004 - q[:, 2]) / (mouth[2] + 0.004 - menton[2]), 0, 1.4)
        o[:, 2] += K["shorten"] * below * fy
        o[:, 0] += (q[:, 0] - H0[0]) * K["wide"] * smoothstep(menton[2] - 0.02, mouth[2] + 0.012, q[:, 2])
        # cheeks: full and low, at the height between nose and mouth
        c = falloff(np.linalg.norm(np.stack([(ax - 0.044), (q[:, 2] - mouth[2] - 0.012)], 1), axis=1), 0.045) * fy
        o[:, 0] += sx * K["cheek"] * 0.7 * c; o[:, 1] -= K["cheek"] * c
        # chin: rounder and further back
        o[:, 1] += 0.012 * K["chin"] * t * falloff(ax, 0.05) * fy
        o[:, 1] -= K["forehead"] * falloff(np.linalg.norm(np.stack([ax * 0.7, q[:, 2] - eye_z - 0.062], 1), axis=1), 0.06) * fy
        o[:, 2] -= K["eye_down"] * smoothstep(eye_z + 0.07, eye_z + 0.02, q[:, 2]) * (0.35 + 0.65 * smoothstep(menton[2] - 0.02, eye_z - 0.01, q[:, 2])) * fy * smoothstep(menton[2] - 0.05, menton[2], q[:, 2])
        return o

    base = shape(B)[weld]
    base[~is_skin] = shape(co[~is_skin])
    out = base.copy(); core = np.zeros(len(co))

    def piece(c, core, outer, metric, move, edge=None):
        """Lays `move` (the feature as one piece) over the base: whole inside `core`, faded out at `outer`, flush in depth."""
        d = np.linalg.norm((co - c) * metric, axis=1)
        if edge is not None:            # measured from the feature's own open edge
            d = np.min(np.linalg.norm(co[:, None] - co[edge][None], axis=2), axis=1)
        w = 1 - smoothstep(core, outer, d)
        w = w * (co[:, 1] < c[1] + 0.045)
        T = move(co)
        ring = np.nonzero(is_skin & (d > core) & (d < outer) & (co[:, 1] < c[1] + 0.03))[0]
        T = T + np.array([0.0, float(np.mean(base[ring, 1] - T[ring, 1])) if len(ring) else 0.0, 0.0])
        return w, T

    def centre(c):
        return shape(np.array([c], dtype=float))[0]

    # nose first, then mouth, then eyes: later pieces win where they touch
    cn = nose + np.array([0.0, 0.012, 0.002]); gn = centre(cn) + np.array([0.0, 0.0, K["nose_up"]])
    w, T = piece(cn, 0.017, 0.03, np.array([0.95, 0.6, 1.0]), lambda q: gn + (q - cn) * K["nose"])
    T[:, 1] += K["nose_in"]
    w = np.where(is_skin, w, 0.0); core = np.maximum(core, w); w = w[:, None]; out = out * (1 - w) + T * w
    cm = np.array([H0[0], mouth[1] + 0.008, mouth[2]]); gm = centre(cm) + np.array([0.0, 0.0, K["mouth_up"]])

    def lips(q):
        r = gm + (q - cm) * K["mouth"]
        b = np.clip(np.abs(q[:, 0] - H0[0]) / 0.026, 0, 1.3) ** 2
        r[:, 2] += K["smile"] * b; r[:, 1] += 0.0015 * b
        return r
    w, T = piece(cm, 0.02, 0.032, np.array([0.5, 0.4, 1.15]), lips)
    w = np.where(is_skin, w, 0.0); core = np.maximum(core, w); w = w[:, None]; out = out * (1 - w) + T * w
    lash = ~is_skin & ~is_eye & ~is_brow
    for c, sx in ((eye_c[0], 1), (eye_c[1], -1)):
        c = np.array(c); ge = centre(c) + np.array([sx * K["eye_apart"], 0.0, 0.0])

        def lids(q, c=c, ge=ge):
            r = (q - c) * K["eye"]
            r[:, 2] *= K["eye_tall"]
            # wide awake: the upper lid stands higher over the iris, the lower one a hair lower
            up = q[:, 2] - c[2]; mid = falloff(np.abs(q[:, 0] - c[0]), 0.02)
            r[:, 2] += K["awake"] * mid * np.clip(up / 0.007, 0, 1)
            return ge + r
        w, T = piece(c, 0.005, 0.019, np.ones(3), lids, np.nonzero(rim & (np.linalg.norm(co - c, axis=1) < 0.03))[0])
        mine = (sx * (co[:, 0] - H0[0]) > 0)
        shift = float((T - lids(co))[0, 1])
        out[is_eye & mine] = (ge + (co - c) * K["eye"])[is_eye & mine] + np.array([0.0, shift, 0.0])
        lw = lash & mine
        T2 = T.copy()
        over = np.clip(sx * (co[:, 0] - c[0]) - 0.013, 0, None)
        T2[:, 0] -= sx * over * K["eye"] * (1 - K["lash_wing"]); T2[:, 2] -= over * 0.4
        out[lw] = T2[lw]
        w = np.where(is_skin & mine, w, 0.0); core = np.maximum(core, w); w = w[:, None]; out = out * (1 - w) + T * w
    # between the pieces the skin gives way evenly: the pieces' displacement from the base spreads harmonically and dies out
    # `spread` metres away, so nothing folds where a feature grew
    rigid = is_skin & (core > 0.97)
    held = np.nonzero(rigid)[0]; reach = np.min(np.linalg.norm(co[:, None] - co[held][None], axis=2), axis=1)
    free = (is_skin & ~rigid & (reach < K["spread"]))[first]
    Q = np.where(rigid[:, None], out - base, 0.0)[first]
    for _ in range(K["seam"]):
        Q = Q + np.where(free[:, None], relax_step(Q), 0.0)
    out[is_skin] = (base + Q[weld])[is_skin]
    # an adult's eye sockets still show as bags once the eyes have grown: let the skin run smoothly from the lids to the cheek
    edges = np.nonzero(rim & is_skin)[0]; d = np.min(np.linalg.norm(co[:, None] - co[edges][None], axis=2), axis=1)
    skin_i = np.nonzero(is_skin)[0]
    level = smoothstep(eye_z - 0.002, eye_z - 0.008, co[:, 2]); near = np.min([np.linalg.norm(co - np.array(c), axis=1) for c in eye_c], axis=0)
    soft = (is_skin * smoothstep(0.0012, 0.0055, d) * smoothstep(0.045, 0.030, near) * level)[first]; Q = out[first]
    balls = []
    for c, sx in ((eye_c[0], 1), (eye_c[1], -1)):
        ball = out[is_eye & (sx * (co[:, 0] - H0[0]) > 0)]; A = np.c_[2 * ball, np.ones(len(ball))]
        fit = np.linalg.lstsq(A, (ball ** 2).sum(1), rcond=None)[0]; R = float(np.sqrt(fit[3] + (fit[:3] ** 2).sum()))
        reachable = np.linalg.norm(Q - fit[:3], axis=1); balls.append((fit[:3], R, np.where(reachable < R + 0.012, R + 0.0016, 0.0)))
        print("BALL", fit[:3].round(4), round(R, 4), "spread", round(float(np.abs(np.linalg.norm(ball - fit[:3], axis=1) - R).max()), 4), flush=True)
    for _ in range(K["bags"]):
        Q = Q + (0.7 * soft)[:, None] * relax_step(Q)
        for ce, R, least in balls:   # a lid lies on its eyeball
            v = Q - ce; h = np.linalg.norm(v, axis=1); sunk = (soft > 0) & (h < least) & (v[:, 1] < 0.004)
            Q[sunk] = ce + v[sunk] * (least[sunk] / h[sunk])[:, None]
    gave = Q[weld] - out
    out[is_skin] = Q[weld][is_skin]
    for i in np.nonzero(lash)[0]:   # the lower lashes stay on their lid
        dd = np.linalg.norm(co[skin_i] - co[i], axis=1); j = np.argsort(dd)[:4]; ww = 1 / (dd[j] + 5e-4)
        out[i] += (gave[skin_i[j]] * ww[:, None]).sum(0) / ww.sum()
    for c, sx in ((eye_c[0], 1), (eye_c[1], -1)):
        mine = (sx * (co[:, 0] - H0[0]) > 0)
        ge = centre(np.array(c)) + np.array([sx * K["eye_apart"], 0.0, 0.0])
        # the brow: as one piece, thinner and shorter, a level arch above the new eye, lying on the base
        b = np.nonzero(is_brow & mine)[0]
        if len(b):
            x = co[b, 0]; z = co[b, 2]; mid = (x.min() + x.max()) / 2; half = (x.max() - x.min()) / 2
            u = (x - mid) / half; line = np.polyval(np.polyfit(u, z, 4), u)
            nx = ge[0] + (x - mid) * K["brow_len"] * K["eye"] * 0.92 + sx * 0.001
            nz = ge[2] + 0.0195 * K["eye"] + K["brow_up"] + (z - line) * K["brow_thick"] - 0.0035 * u * u - K["brow_tilt"] * np.clip(-sx * u, 0, 1) ** 1.5
            S = out[is_skin & (co[:, 1] < H0[1])]
            # depth from the base skin nearest in front view, keeping the brow's own thickness
            for k, i in enumerate(b):
                dd = (S[:, 0] - nx[k]) ** 2 + (S[:, 2] - nz[k]) ** 2
                j = np.argsort(dd)[:6]; ww = 1 / (dd[j] + 2e-6)
                out[i] = (nx[k], float((S[j, 1] * ww).sum() / ww.sum()) - 0.0022, nz[k])
    return out - co


def build(body, arm, spec):
    me = body.data
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float64); me.vertices.foreach_get("co", co); co = co.reshape(n, 3)
    co = co @ np.array(body.matrix_world.to_3x3()).T + np.array(body.matrix_world.translation)
    nor = np.empty(n * 3, dtype=np.float64); me.vertices.foreach_get("normal", nor); nor = nor.reshape(n, 3)

    # materials per vertex: skin relaxes, eyes and brows only follow
    mats = [s.material.name if s.material else "" for s in body.material_slots]
    is_skin = np.zeros(n, bool); is_eye = np.zeros(n, bool)
    for p in me.polygons:
        name = mats[p.material_index]
        for vi in p.vertices:
            if name == "M_Eyes":
                is_eye[vi] = True
            elif name != "M_Brows":
                is_skin[vi] = True
    is_skin &= ~is_eye

    # region weights per vertex
    gname = {g.index: g.name for g in body.vertex_groups}
    regions = C.REGIONS
    rw = np.zeros((n, len(regions)))
    for v in me.vertices:
        for g in v.groups:
            nm = gname.get(g.group)
            if nm is not None:
                rw[v.index, regions.index(C.region_of_bone(nm))] += g.weight
    rw /= np.maximum(rw.sum(1, keepdims=True), 1e-9)
    R = {r: rw[:, i] for i, r in enumerate(regions)}
    w_head = R["head"]

    # weld: the importer keeps UV-seam duplicates apart; relax on the welded graph so seams do not open
    keymap = {}; weld = np.empty(n, dtype=np.int64)
    for i in range(n):
        k = (round(co[i, 0], 5), round(co[i, 1], 5), round(co[i, 2], 5), bool(is_skin[i]))
        weld[i] = keymap.setdefault(k, len(keymap))
    m = len(keymap)
    first = np.full(m, -1, dtype=np.int64)
    for i in range(n - 1, -1, -1):
        first[weld[i]] = i
    ea = []; eb = []
    for e in me.edges:
        a, b = weld[e.vertices[0]], weld[e.vertices[1]]
        if a != b:
            ea += [a, b]; eb += [b, a]
    ea = np.array(ea); eb = np.array(eb)
    deg = np.maximum(np.bincount(ea, minlength=m), 1).astype(np.float64)

    def neighbour_mean(x):
        out = np.zeros_like(x)
        np.add.at(out, ea, x[eb])
        return out / (deg[:, None] if x.ndim == 2 else deg)

    def relax(pos, rate, iters):
        p = pos.copy()
        for _ in range(iters):
            p += (0.5 * rate)[:, None] * (neighbour_mean(p) - p)
        return p

    P = co[first]; Wskin = is_skin[first]
    Rw = {r: R[r][first] for r in regions}
    L = M.landmarks(body, arm)
    H0 = np.array(L["H0"]); nose = np.array(L["nose"]); chin = np.array(L["chin"]); menton = np.array(L["menton"])
    eyes = co[is_eye]
    eye_c = [eyes[eyes[:, 0] > 0].mean(0), eyes[eyes[:, 0] < 0].mean(0)]
    eye_z = (eye_c[0][2] + eye_c[1][2]) / 2
    mouth_z = nose[2] - 0.35 * (nose[2] - menton[2])
    prof = np.array([p for p in L["profile"]])
    near = prof[np.abs(prof[:, 2] - mouth_z) < 0.004]
    mouth = near[np.argmin(near[:, 1])] if len(near) else np.array([H0[0], nose[1] + 0.01, mouth_z])

    # ---- body: relax ----
    hands = Rw["hand_l"] + Rw["hand_r"]; feet = Rw["foot_l"] + Rw["foot_r"]
    d_eye = np.minimum(np.linalg.norm(P - eye_c[0], axis=1), np.linalg.norm(P - eye_c[1], axis=1))
    ear = smoothstep(0.055, 0.075, np.abs(P[:, 0] - H0[0])) * (Rw["head"] > 0.5)        # ears stay crisp
    head_rate = spec["head_rate"] * smoothstep(0.02, 0.04, d_eye) * (1 - ear)
    # the face is taken by position as well: the chin and jaw are partly skinned to the neck, and must not relax with it
    face_w = np.maximum(smoothstep(0.15, 0.85, Rw["head"]),
                        smoothstep(menton[2] - 0.03, menton[2] - 0.008, P[:, 2]) * smoothstep(H0[1] + 0.03, H0[1] - 0.035, P[:, 1]))
    rate = (1 - hands) * (1 - feet)
    rate = rate * (1 - face_w) + head_rate * face_w
    rate = np.where(Wskin, np.clip(rate, 0, 1), 0.0)
    Nw = np.zeros((m, 3)); np.add.at(Nw, weld, nor); Nw /= np.maximum(np.linalg.norm(Nw, axis=1, keepdims=True), 1e-9)
    Q = relax(P, rate, spec["body_iters"])
    # A Laplacian also shrinks every limb. Keep only the movement along the normal, and of that only the part that differs
    # from its surroundings (bulges go in, grooves come out); the even, inward part is the shrinkage and is dropped.
    h = np.einsum("ij,ij->i", Q - P, Nw)
    low = h.copy()
    for _ in range(spec["low_iters"]):
        low = 0.5 * low + 0.5 * neighbour_mean(low)
    D = Nw * ((h - low) * (rate > 0) * spec["relax"])[:, None]
    # bust and pectorals: each relaxes much further, as a membrane held by the sternum, collarbones, ribs and flank
    P1 = P + D
    sp3 = np.array(arm.matrix_world @ arm.data.bones["spine_03"].head_local); nk = np.array(arm.matrix_world @ arm.data.bones["neck_01"].head_local)
    chest = np.zeros(m)
    for sx in (1, -1):
        # apex of the bust / pectoral: the most forward chest skin between the top of the chest bone and the collarbones
        cand = np.nonzero(Wskin & (Rw["chest"] > 0.6) & (sx * P[:, 0] > 0.04) & (sx * P[:, 0] < 0.16) & (P[:, 2] > sp3[2] - 0.06) & (P[:, 2] < nk[2] - 0.06))[0]
        if len(cand):
            apex = P[cand[np.argmin(P[cand, 1])]]
            d = np.linalg.norm((P - apex) * np.array([1.0, 0.6, 1.0]), axis=1)
            chest = np.maximum(chest, plateau(d, spec["bust_core"], spec["bust_radius"]) * (P[:, 1] < apex[1] + 0.12))
    chest = np.where(Wskin, chest * smoothstep(0.008, 0.02, np.abs(P[:, 0] - H0[0])) * (1 - Rw["upperarm_l"] - Rw["upperarm_r"]).clip(0, 1), 0.0)
    P2 = P1 + spec["bust"] * (relax(P1, np.clip(chest * spec["chest_rate"], 0, 1), spec["chest_iters"]) - P1)
    # glutes likewise, from behind
    back = smoothstep(0.02, 0.08, P[:, 1] - H0[1])
    seat = np.where(Wskin, (Rw["hips"] + 0.6 * (Rw["thigh_l"] + Rw["thigh_r"])) * back, 0.0)
    # the collarbones and the notch between them: a child's thin neck would pull them into a dark ledge
    dz = P[:, 2] - (nk[2] - 0.030); collar = np.where(Wskin, smoothstep(-0.085, -0.045, dz) * smoothstep(0.050, 0.015, dz) * smoothstep(0.15, 0.10, np.abs(P[:, 0] - H0[0])) * smoothstep(nk[1] + 0.02, nk[1] - 0.02, P[:, 1]), 0.0)
    P2 = P2 + spec["collar"] * (relax(P2, np.clip(collar, 0, 1), spec["chest_iters"]) - P2)
    Q = P2 + spec["seat"] * (relax(P2, np.clip(seat * spec["seat_rate"], 0, 1), spec["chest_iters"] // 3) - P2)
    D = Q - P

    # ---- body: soft layer along the relaxed normals ----
    pad = np.zeros(m)
    for r, a in spec["pad"].items():
        pad += Rw[r] * a
    for _ in range(spec["pad_smooth"]):
        pad = 0.5 * pad + 0.5 * neighbour_mean(pad)
    D += Nw * (pad * Wskin)[:, None]
    D *= spec["body"]

    child = spec.get("child")
    # back to every vertex; brows take the skin's movement under them, eyeballs none
    Dv = D[weld]
    kd = kdtree.KDTree(int(is_skin.sum())); skin_idx = np.nonzero(is_skin)[0]
    for i in skin_idx:
        kd.insert(Vector(co[i]), int(i))
    kd.balance()
    for i in np.nonzero(~is_skin & ~is_eye)[0]:
        near = kd.find_n(Vector(co[i]), 8)
        Dv[i] = np.mean([D[weld[j]] for _, j, _ in near], axis=0)
    Dv[is_eye] = 0.0

    if child:
        K = dict(CHILD); K.update(child)
        # brows and lashes share a material: whole islands tell them apart (a brow lies above the eye, a lash around it)
        isle = np.arange(n)
        ei = np.array([e.vertices[:] for e in me.edges]); own = np.arange(len(first))
        while True:
            lo = np.minimum(own[weld[ei[:, 0]]], own[weld[ei[:, 1]]]); was = own.copy()
            np.minimum.at(own, weld[ei[:, 0]], lo); np.minimum.at(own, weld[ei[:, 1]], lo)
            if (own == was).all():
                break
        isle = own[weld]; is_arch = np.zeros(n, bool); hair = ~is_skin & ~is_eye & (w_head > 0.5)
        for k in np.unique(isle[hair]):
            m = hair & (isle == k)
            is_arch |= m & (co[m][:, 2].mean() > eye_z + 0.012)
        fwv = np.maximum(smoothstep(0.15, 0.85, w_head), smoothstep(menton[2] - 0.03, menton[2] - 0.008, co[:, 2]) * smoothstep(H0[1] + 0.03, H0[1] - 0.035, co[:, 1]))
        # the lids' skin: what lies against the eyeballs
        from mathutils.kdtree import KDTree as Tree
        balls = np.nonzero(is_eye)[0]; tree = Tree(len(balls))
        for k, i in enumerate(balls):
            tree.insert(Vector(co[i]), k)
        tree.balance()
        rim = np.array([is_skin[i] and w_head[i] > 0.5 and tree.find(Vector(co[i]))[2] < 0.0032 for i in range(n)])
        H = child_head(K, co, is_skin, is_eye, is_arch, weld, first, lambda x: neighbour_mean(x) - x, face_w, ear, H0, eye_c, nose, mouth, menton, rim)
        Dv = Dv * (1 - fwv)[:, None] + H * fwv[:, None]
        return Dv, {"child": True, "max": round(float(np.linalg.norm(Dv, axis=1).max()), 4), "verts": n}

    # ---- face: the grown-up relief relaxed first ----
    p0 = co
    if spec["face_smooth"]:
        F = P + 0.0
        cm0 = np.array([H0[0], mouth[1] + 0.004, mouth[2]])
        lips = np.linalg.norm((P - cm0) * np.array([0.62, 0.5, 1.7]), axis=1)
        tipd = np.linalg.norm(P - (nose + np.array([0.0, 0.012, 0.0])), axis=1)
        keep = np.minimum.reduce([smoothstep(0.0165, 0.026, d_eye), smoothstep(0.018, 0.03, lips), smoothstep(0.004, 0.02, tipd)])
        # below the hairline only (the scalp's triangles are far coarser), and a shrink-free low pass (Taubin)
        frate = np.where(Wskin, keep * (1 - ear) * face_w * smoothstep(H0[1] + 0.03, H0[1] - 0.03, P[:, 1]) * smoothstep(eye_z + 0.06, eye_z + 0.03, P[:, 2]), 0.0)
        for _ in range(spec["face_smooth"]):
            F += (0.6 * frate)[:, None] * (neighbour_mean(F) - F)
            F -= (0.625 * frate)[:, None] * (neighbour_mean(F) - F)
        p0 = co + (F - P)[weld] * is_skin[:, None] * spec["face"]
        for i in np.nonzero(~is_skin & ~is_eye)[0]:            # brows and lashes ride on the skin under them
            near = kd.find_n(Vector(co[i]), 6)
            p0[i] = co[i] + np.mean([(F - P)[weld[j]] for _, j, _ in near], axis=0) * spec["face"]
        Dv += p0 - co

    # ---- face: space warps on everything the head carries ----
    p = p0
    fy = smoothstep(H0[1] + 0.03, H0[1] - 0.035, p[:, 1])            # 1 on the face's front, 0 behind the ears
    hw = np.maximum(smoothstep(0.15, 0.85, w_head), smoothstep(menton[2] - 0.03, menton[2] - 0.008, p[:, 2]) * fy)
    W = np.zeros((n, 3))
    # lower face shorter: everything below the eyes moves up, more the lower it is
    z_ref = eye_z - 0.012
    W[:, 2] += spec["face_shorten"] * np.clip(z_ref - p[:, 2], 0, None) * fy
    # jaw narrower and chin back, growing from the mouth down to the menton
    t = np.clip((mouth[2] + 0.012 - p[:, 2]) / (mouth[2] + 0.012 - menton[2]), 0, 1)
    W[:, 0] -= (p[:, 0] - H0[0]) * spec["jaw_narrow"] * t * t * fy
    W[:, 1] += spec["chin_back"] * t * fy * smoothstep(0.06, 0.02, np.abs(p[:, 0] - H0[0]))
    # smaller chin
    cc = chin + np.array([0.0, 0.02, -0.006])
    W += (p - cc) * np.array([1.0, 1.0, 0.0]) * ((spec["chin_scale"] - 1) * falloff(np.linalg.norm(p - cc, axis=1), spec["chin_radius"]))[:, None]   # not in height: the lips stay closed
    # smaller, shorter nose
    cn = nose + np.array([0.0, spec["nose_depth"], 0.004])
    f = falloff(np.linalg.norm((p - cn) * np.array([1.0, 1.0, 0.8]), axis=1), spec["nose_radius"])
    W += (p - cn) * np.array([1.0, 1.0, 0.4]) * ((spec["nose_scale"] - 1) * f)[:, None]
    W[:, 2] += spec["nose_lift"] * f
    # smaller mouth
    cm = np.array([H0[0], mouth[1] + 0.006, mouth[2]])
    dm = np.linalg.norm((p - cm) * np.array([0.8, 1.0, 1.6]), axis=1)
    W[:, 0] -= (p[:, 0] - H0[0]) * spec["mouth_narrow"] * falloff(dm, spec["mouth_radius"])
    # larger eyes (the eyeball's core scales rigidly, the lids follow)
    for c in eye_c:
        f = plateau(np.linalg.norm(p - c, axis=1), spec["eye_core"], spec["eye_radius"])
        W += (p - c) * ((spec["eye_scale"] - 1) * f)[:, None]
    # fuller cheeks and a rounder forehead, along the skin's normal direction at the landmark
    for sx in (1, -1):
        # mouth corners up a little, brows up and level (an adult's brow sits low and slants to the nose)
        W[:, 2] += spec["smile"] * falloff(np.linalg.norm(p - np.array([H0[0] + sx * 0.024, mouth[1] + 0.008, mouth[2]]), axis=1), 0.018)
        W[:, 2] += spec["brow_lift"] * falloff(np.linalg.norm((p - np.array([H0[0] + sx * 0.034, eye_c[0][1] - 0.02, eye_z + 0.024])) * np.array([0.7, 0.6, 1.0]), axis=1), 0.03)
        W[:, 2] += spec["brow_inner"] * falloff(np.linalg.norm(p - np.array([H0[0] + sx * 0.016, eye_c[0][1] - 0.03, eye_z + 0.018]), axis=1), 0.02)
        target = np.array([H0[0] + sx * 0.042, 0.0, mouth[2] + 0.6 * (eye_z - mouth[2])])
        cand = np.nonzero(is_skin & (np.abs(p[:, 0] - target[0]) < 0.006) & (np.abs(p[:, 2] - target[2]) < 0.006))[0]
        if len(cand):
            ci = cand[np.argmin(p[cand, 1])]
            f = falloff(np.linalg.norm(p - p[ci], axis=1), spec["cheek_radius"])
            W += nor[ci] * (spec["cheek"] * f)[:, None]
    cand = np.nonzero(is_skin & (np.abs(p[:, 0] - H0[0]) < 0.006) & (np.abs(p[:, 2] - (eye_z + 0.06)) < 0.006))[0]
    if len(cand):
        ci = cand[np.argmin(p[cand, 1])]
        f = falloff(np.linalg.norm(p - p[ci], axis=1), spec["forehead_radius"])
        W += np.array([0.0, -1.0, 0.0]) * (spec["forehead"] * f)[:, None]
    ax = np.abs(p[:, 0] - H0[0])
    if spec["head_wide"]:
        W[:, 0] += (p[:, 0] - H0[0]) * spec["head_wide"] * smoothstep(menton[2] - 0.01, mouth[2] + 0.01, p[:, 2])
    if spec["bridge"]:
        # the bridge between the eyes and the tip: a child's profile is a shallow scoop
        t = smoothstep(eye_z + 0.03, eye_z + 0.004, p[:, 2]) * smoothstep(nose[2] - 0.002, nose[2] + 0.014, p[:, 2])
        W[:, 1] += spec["bridge"] * t * falloff(ax, 0.02) * fy
    if spec["face_drop"]:
        t = smoothstep(eye_z + 0.075, eye_z + 0.02, p[:, 2]) * smoothstep(menton[2] + 0.012, eye_z - 0.02, p[:, 2])
        W[:, 2] -= spec["face_drop"] * t * fy
    if spec["round"]:
        t = falloff(p[:, 2] - (mouth[2] + 0.004), 0.05) * smoothstep(0.018, 0.05, ax) * smoothstep(H0[1] + 0.045, H0[1] - 0.01, p[:, 1])
        W[:, 0] += (p[:, 0] - H0[0]) * spec["round"] * t
    if spec["lid_open"]:
        # upper lids and lashes up off the iris, lower lids a touch down
        for c in eye_c:
            d = np.linalg.norm((p - c)[:, [0, 2]] * np.array([0.85, 1.0]), axis=1)
            up = smoothstep(0.004, 0.011, p[:, 2] - c[2]) - 0.35 * smoothstep(0.005, 0.011, c[2] - p[:, 2])
            W[:, 2] += spec["lid_open"] * up * falloff(np.clip(d - 0.008, 0, None), 0.02) * fy * ~is_eye
    if spec["ear_scale"] != 1.0 or spec["ear_in"]:
        for sx in (1, -1):
            e = np.nonzero(is_skin & (sx * (p[:, 0] - H0[0]) > 0.066) & (w_head > 0.5) & (np.abs(p[:, 2] - (eye_z - 0.012)) < 0.045))[0]
            if len(e) < 6:
                continue
            tip = p[e[np.argmax(sx * p[e, 0])]]
            root = np.array([H0[0] + sx * 0.07, tip[1] - 0.012, tip[2] - 0.012])
            f = smoothstep(0.066, 0.074, sx * (p[:, 0] - H0[0])) * falloff(np.clip(np.linalg.norm((p - tip) * np.array([1, 1, 0.8]), axis=1) - 0.025, 0, None), 0.03)
            W += (p - root) * ((spec["ear_scale"] - 1) * f)[:, None]
            W[:, 0] -= (p[:, 0] - root[0]) * spec["ear_in"] * f
    Dv += W * hw[:, None] * spec["face"]
    if spec["lash_wing"] != 1.0:
        lash = ~is_skin & ~is_eye & (w_head > 0.5) & (p[:, 2] <= eye_z + 0.008)
        for c, sx in ((eye_c[0], 1), (eye_c[1], -1)):
            over = np.clip(sx * (p[:, 0] - c[0]) - 0.013, 0, None) * lash
            Dv[:, 0] -= sx * over * (1 - spec["lash_wing"]) * spec["face"]
            Dv[:, 2] -= over * 0.35 * spec["face"]
    # thinner, more level brows (the brow mesh only): an adult's heavy, slanted brow reads as a frown on a small face
    is_brow = ~is_skin & ~is_eye & (p[:, 2] > eye_z + 0.008) & (w_head > 0.5)
    for sx in (1, -1):
        idx = np.nonzero(is_brow & (sx * (p[:, 0] - H0[0]) > 0))[0]
        if len(idx) < 8:
            continue
        x = p[idx, 0]; z = p[idx, 2]
        slope, z0 = np.polyfit(x, z, 1)
        line = slope * x + z0                                  # the brow's own centre line
        Dv[idx, 2] += spec["face"] * ((spec["brow_thin"] - 1) * (z - line) - spec["brow_level"] * slope * (x - x.mean()))

    report = {"landmarks": {"nose": nose.round(4).tolist(), "chin": chin.round(4).tolist(), "menton": menton.round(4).tolist(),
                            "mouth": mouth.round(4).tolist(), "eye_l": eye_c[0].round(4).tolist(), "eye_r": eye_c[1].round(4).tolist()},
              "max": round(float(np.linalg.norm(Dv, axis=1).max()), 4),
              "mean_body": round(float(np.linalg.norm(Dv[w_head < 0.1], axis=1).mean()), 4),
              "verts": n, "welded": m}
    return Dv, report


def load_spec(path=None):
    spec = dict(DEFAULTS)
    if path and os.path.exists(path):
        with open(path) as f:
            over = json.load(f)
        pad = dict(spec["pad"]); pad.update(over.pop("pad", {})); spec.update(over); spec["pad"] = pad
    return spec


def add_key(body, arm, spec, name=KEY):
    """Adds (or replaces) a shape key built from `spec` on a prepared body (`young` by default); returns the report."""
    keys = body.data.shape_keys
    if not keys:
        body.shape_key_add(name="Basis", from_mix=False)
    elif name in keys.key_blocks:
        body.shape_key_remove(keys.key_blocks[name])
    for kb in body.data.shape_keys.key_blocks:
        kb.value = 0.0
    Dv, report = build(body, arm, spec)
    inv = np.array(body.matrix_world.inverted().to_3x3())
    key = body.shape_key_add(name=name, from_mix=False)
    n = len(body.data.vertices)
    base = np.empty(n * 3); body.data.vertices.foreach_get("co", base)
    key.data.foreach_set("co", (base.reshape(n, 3) + Dv @ inv.T).ravel())
    key.slider_min = 0.0; key.slider_max = 1.5
    return report


def main():
    a = C.args()
    body = bpy.data.objects["Body"]
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    print("STAGE_MORPH", json.dumps(add_key(body, arm, load_spec(a.get("spec")), a.get("key", KEY))))
    if a.get("save-as"):
        bpy.ops.wm.save_as_mainfile(filepath=a["save-as"], compress=True, copy=True)
    elif not a.get("no-save"):
        bpy.ops.wm.save_mainfile(compress=True)


if __name__ == "__main__":
    main()
