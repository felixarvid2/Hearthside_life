"""Builds the ten reference figures.  blender -b --factory-startup --python build.py -- --src <dir with keyed bodies> --out X.blend [--only F_adult,..] [--shots prefix]"""
import bpy, sys, os, math, json, importlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figures as FG, geometry as G, clothes as K, surface as S, proportions as PR, likeness as LK
from mathutils import Matrix, Vector


def args():
    a = sys.argv[sys.argv.index("--") + 1:]; return {a[i][2:]: a[i + 1] for i in range(0, len(a), 2)}


A = args(); REFS = A.get("refs")


def collection(name, parent):
    c = bpy.data.collections.new(name); parent.children.link(c); return c


def material(name, rgb, rough=.85):
    m = bpy.data.materials.get(name)
    if not m:
        m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree.nodes["Principled BSDF"]; n.inputs["Base Color"].default_value = (*rgb, 1); n.inputs["Roughness"].default_value = rough
        n.inputs["Specular IOR Level"].default_value = .25; m.diffuse_color = (*rgb, 1)
    return m


def figure(fid, root):
    cfg = FG.FIG[fid]; b = cfg["body"]; col = collection(fid, root)
    with bpy.data.libraries.load(os.path.join(A["src"], b + "_keyed.blend")) as (s, d): d.objects = ["Armature", "Body"]
    arm = next(o for o in d.objects if o.type == "ARMATURE"); body = next(o for o in d.objects if o.type == "MESH")
    arm.name = fid + "_Rigg"; body.name = fid + "_Kropp"; col.objects.link(arm); col.objects.link(body); arm.show_in_front = True; arm.hide_render = True
    me = body.data; base = G.coords(me, "Basis"); mats = [m.name.split(".")[0] for m in me.materials]
    mi = np.zeros(len(base), int)
    for p in me.polygons: mi[list(p.vertices)] = p.material_index
    skin = mi == mats.index("M_Skin"); eyes = mi == mats.index("M_Eyes"); brows = mi == mats.index("M_Brows")
    W = G.weights(body); hw = np.clip(W["Head"], 0, 1); s = G.SRC[b]
    head = np.maximum(G.smooth(.15, .85, hw), G.smooth(s["menton"] - .03, s["menton"] - .008, base[:, 2]) * G.smooth(.04, -.03, base[:, 1]))
    co = base.copy()
    for k, v in cfg["keys"].items():
        if v: co += (G.coords(me, k) - base) * v * (1 - head)[:, None]
    hj = np.maximum(hw, G.smooth(s["menton"] - .02, s["menton"] + .004, base[:, 2] + np.clip(-base[:, 1], 0, .1) * .22) * (G.smooth(.075, -.015, base[:, 1]) if fid in PR.SPEC else G.smooth(.040, .004, base[:, 1]))); hg = body.vertex_groups["Head"]      # the jaw belongs to the head bone, not the neck
    for v in me.vertices:
        k = float(hj[v.index])
        if k > hw[v.index] + .01 and skin[v.index]:
            for q in list(v.groups):
                if q.group != hg.index: body.vertex_groups[q.group].add([v.index], q.weight * (1 - k) / max(1 - hw[v.index], 1e-6), "REPLACE")
            hg.add([v.index], k, "REPLACE")
    W = G.weights(body)
    adj = G.adjacency(me, base); hf = np.clip(sum(W[n] for n in W if n.startswith(("hand", "index", "middle", "ring", "pinky", "thumb", "foot", "ball"))), 0, 1)
    if cfg.get("relax"): co = G.relax(co, adj, np.where(skin, (1 - head) * (1 - hf), 0), cfg["relax"])
    H = G.Head(fid, base, skin)
    if cfg.get("face_relax"):
        ce = H.eye_src; d = np.min([np.linalg.norm(base - ce * [q, 1, 1], axis=1) for q in (1, -1)], 0)
        lip = np.linalg.norm((base - [0, -.092, s["lips"][1]]) * [.55, .5, 1.6], axis=1); nose = np.linalg.norm(base - [0, -.10, s["nose"][0] - .006], axis=1)
        keep = np.min([G.smooth(.018, .032, d), G.smooth(.018, .03, lip), G.smooth(.012, .026, nose), G.smooth(.078, .072, np.abs(base[:, 0]))], 0)
        co = G.relax(co, adj, np.where(skin, keep * head * G.smooth(.05, .0, base[:, 1]), 0), cfg["face_relax"])
    rim = {}; young = fid in PR.SPEC; before = co; ear_n = {"ubc_female": 45, "ubc_male": 0}[b] if not young else 14
    polys = [tuple(p.vertices) for p in me.polygons if p.material_index != mats.index("M_Brows")]; is_eye = [p.material_index == mats.index("M_Eyes") for p in me.polygons if p.material_index != mats.index("M_Brows")]
    for turn in range(6 if young else 1):                 # young figures: the lids are opened until the visible eye measures what the board shows
        H = G.Head(fid, base, skin); co = H(before); lobe = G.smooth(.077, .083, np.abs(base[:, 0])) * head * G.smooth(s["ear"][2] - .02, s["ear"][2] - .008, base[:, 2]) * (base[:, 2] < s["crown"] - .03); co = G.relax(co, adj, np.where(skin, lobe, 0), ear_n)          # rounds the ears off
        if young: co = PR.round_ears(co, base, lobe * skin, H)
        for q in (1, -1):                                 # eyeballs stay spheres, lids rest on them
            e = eyes & (base[:, 0] * q > 0); cs = H.eye_src * [q, 1, 1]; ct = H.eye * [q, 1, 1]
            R = H.R * H.k; ct = ct + [0, R - H.R + .0008, 0]; co[e] = ct + (base[e] - cs) * H.k
            near = skin & (base[:, 0] * q > 0) & (np.linalg.norm(base - cs, axis=1) < .034) & (base[:, 1] < cs[1] + .004)
            v = co[near] - ct; h = np.linalg.norm(v, axis=1); src = np.linalg.norm(base[near] - cs, axis=1)
            least = R + .0009 + np.clip(src - H.R - .001, 0, .004) * .5; fix = h < least; v[fix] *= (least[fix] / h[fix])[:, None]; co[near] = ct + v
            rim[q] = ct
        if not young: break
        from mathutils.bvhtree import BVHTree
        T = BVHTree.FromPolygons([Vector(p) for p in co], polys); see = lambda x, z: (lambda h: h[0] is not None and is_eye[h[2]])(T.ray_cast(Vector((x, -.4, z)), Vector((0, 1, 0)))); ex, ez = H.eye[0], H.eye[2]; f = FG.FACES[fid]; w2, h2 = f["eye"][2] * H.u / 2, f["eye"][3] * H.u / 2; st = .0002
        reach = lambda dx, dz: next((i * st for i in range(1, 130) if not see(ex + dx * i * st, ez + dz * i * st)), .026); up, dn, wi, wo = reach(0, 1), reach(0, -1), reach(-1, 0), reach(1, 0); k = f.get("lid", (1, 1, 1))
        print("FIG EYE", fid, turn, "up %.2f down %.2f width %.2f of target" % (up / h2, dn / h2, (wi + wo) / 2 / w2)); f["lid"] = tuple(float(np.clip(a * (t / max(m, .0008)) ** .8, .5, 3.2)) for a, t, m in zip(k, (w2, h2, h2), ((wi + wo) / 2, up, dn)))
    if young:                                             # a small nose: what stands out from the face plane is lowered
        fz = H.f; zt, zb = H.Z(fz["eye"][1]), H.Z((fz["nose"][1] + fz["mouth"][0]) / 2); mid = lambda z: co[skin & (np.abs(co[:, 0]) < .007) & (np.abs(co[:, 2] - z) < .004), 1].min(initial=-.05); yt, yb = mid(zt), mid(zb); k = dict(baby=.42, child=.62, teen=.80)[cfg["stage"]]
        flat = yb + (yt - yb) * np.clip((co[:, 2] - zb) / (zt - zb), 0, 1); out = np.clip(flat - co[:, 1], 0, None) * skin * G.smooth(zb - .002, zb + .002, co[:, 2]) * G.smooth(zt + .004, zt - .004, co[:, 2]) * G.smooth(fz["nose"][2] * H.u * 2.4, fz["nose"][2] * H.u * 1.5, np.abs(co[:, 0])); co[:, 1] += out * (1 - k)
    if young:                                             # the underside of the jaw goes straight back instead of hanging down
        d = s["menton"] - base[:, 2]; short = np.interp(d, [0, .035, .085], [0, .015, .085]); a = (d > 0) * G.smooth(.055, -.02, base[:, 1]) * G.smooth(.078, .025, np.abs(base[:, 0])); co[:, 2] += (np.minimum(d, .085) - short) * a * skin * (d < .085)
        PR.solve(fid, cfg, arm, s["menton"], base[skin, 0].max()); cfg["fit"] = PR.Fit(co, W, cfg, arm, skin); co = cfg["fit"](co, W)
        hips = G.smooth(.70, .82, base[:, 2]) * G.smooth(1.06, .98, base[:, 2]); arms = G.smooth(.11, .14, np.abs(base[:, 0])) * G.smooth(.25, .18, np.abs(base[:, 0])) * (base[:, 2] > 1.2); co = G.relax(co, adj, np.where(skin, np.maximum(hips, arms), 0), 10)
    else: co = G.body_profile(co, W, cfg, arm)
    under = G.smooth(s["neck"] - .03, s["neck"] + .01, base[:, 2]) * G.smooth(s["menton"] + .012, s["menton"] - .004, base[:, 2] + np.clip(-base[:, 1] - .02, 0, .05) * .25 - np.clip(base[:, 1], 0, .1) * .3)
    co = G.relax(co, adj, np.where(skin, np.maximum(under, G.smooth(s["neck"] - .05, s["neck"], base[:, 2]) * G.smooth(s["menton"] + .030, s["menton"] + .005, base[:, 2]) * G.smooth(-.045, -.02, base[:, 1])) if young else under, 0), 16 if young else 14)         # the seam between jaw and neck
    if young: co = PR.seams(co, W, cfg, arm, adj, skin, 1 - G.smooth(s["menton"] - .004, s["menton"] + .012, base[:, 2]) * G.smooth(.030, .0, base[:, 1]), G.relax, 45, arms); co = PR.slim_neck(co, base, W, cfg, arm, skin, s["menton"]); co = G.relax(co, adj, np.where(skin, G.smooth(s["neck"] - .06, s["neck"], base[:, 2]) * G.smooth(s["menton"] + .045, s["menton"] + .010, base[:, 2]) * G.smooth(-.03, .01, base[:, 1]), 0), 12)
    if young:
        neckfold = G.smooth(s["neck"] - .045, s["neck"] - .010, base[:, 2]) * G.smooth(s["menton"] + .012, s["menton"] - .006, base[:, 2] - np.clip(base[:, 1] + .02, 0, .08) * (.5 if cfg["stage"] == "baby" else .22)); co = PR.seams(co, W, cfg, arm, adj, skin, neckfold, G.relax, 160 if cfg["stage"] == "baby" else 60, neckfold)          # no folds between jaw and shoulders
        round_ = G.smooth(.09, .13, np.abs(base[:, 0])) * G.smooth(.30, .22, np.abs(base[:, 0])) * (base[:, 2] > 1.22); co = PR.seams(co, W, cfg, arm, adj, skin, round_, G.relax, 60, round_)          # round shoulders where collar bone and arm differ in scale
        if REFS: co = LK.outline(fid, co, W, cfg, arm, polys, skin, REFS, G.relax); co = PR.seams(co, W, cfg, arm, adj, skin, round_, G.relax, 20, round_); co = PR.seams(co, W, cfg, arm, adj, skin, 1 - head * G.smooth(.0, -.03, base[:, 1]), G.relax, 4, np.full(len(co), .6))
    if cfg["stage"] == "baby": seat = G.smooth(.98, .90, base[:, 2]) * G.smooth(.15, .10, np.abs(base[:, 0])) * (base[:, 2] > .68); co = PR.seams(co, W, cfg, arm, adj, skin, seat, G.relax, 30, seat)          # a soft, even seat
    if young and cfg["stage"] != "baby": co = PR.plain_front(co, base, W, cfg, arm, adj, skin, G.relax, G.smooth)
    at = me.attributes.new("SpelVertex", "INT", "POINT"); at.data.foreach_set("value", np.arange(len(co), dtype=np.int32))          # index in the game's own body mesh
    body.shape_key_clear(); me.vertices.foreach_set("co", co.ravel()); me.update()
    import bmesh                                          # brows and lashes become their own objects
    bm = bmesh.new(); bm.from_mesh(me); bi = mats.index("M_Brows"); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == bi], context="FACES"); bm.to_mesh(me); bm.free()
    return dict(id=fid, cfg=cfg, col=col, arm=arm, body=body, H=H, co=co, base=base, W=W, skin=skin, rim=rim, plain=bool(REFS) and young)


NAVY = (.215, .235, .310); BLUE = (.290, .330, .415); GREEN = (.470, .500, .430); SLATE = (.36, .37, .40); WINE = (.42, .20, .235)


def base_layer(F):
    """The sheets' own clothes and their replacements. Young figures have no skin under chest and hips in this file: they are always dressed."""
    b, st, col, fid = F["cfg"]["body"], F["cfg"]["stage"], F["col"], F["id"]; B = K.BASE[b]; w = F["wear"] = collection(fid + "_Klader", col); g = F["cfg"].get("cut", {}); fem = b == "ubc_female"
    tyg = lambda n, c: S.matte("Tyg_%s_%s" % (n, fid), c, .9, F["plan"], F["uv"], .55)
    cut = lambda n, f, lift, m: G.cut_shell(F["body"], fid + "_" + n, f, lift, w, mat=m)
    F["full"] = G.coords(F["body"].data); F["tris"] = [tuple(p.vertices) for p in F["body"].data.polygons if p.material_index == len(F["body"].data.materials) - 1]; R = F["rules"] = {}
    neck = dict(neck=(.084, .082, .05)) if fem else dict(neck=(.104, .098, .05), up=.072)
    if st in ("adult", "elder"):
        navy, slate = tyg("Marin", NAVY), tyg("Skiffer", SLATE)
        if fem:
            R[cut("Topp", K.top_field(b, **{**dict(strap=.120, neck=(.088, .122, .10), hem=1.222), **g.get("top", {})}), .003, navy)] = "t != 0 or u != 0"
            R[cut("Trosa", K.brief_field(b, waist=1.02, front=.66, drop=.030 if st == "elder" else .016), .003, navy)] = "u != 0 or (n == 2 and t != 3)"
            R[cut("Linne", K.top_field(b, strap=.118, neck=(.088, .10, .07), hem=1.10), .0035, slate)] = "t != 0 or u != 1"
            R[cut("Boxer", K.leg_field(b, .79, waist=1.055), .0035, slate)] = "u != 1 or (n == 2 and t != 3)"
        else:
            R[cut("Trunks", K.leg_field(b, .835, waist=1.045), .003, navy)] = "u != 0 or (n == 2 and t != 3)"
            R[cut("Kalsong", K.brief_field(b, waist=1.045, front=.45, back=.25, drop=.012), .003, slate)] = "u != 1 or (n == 2 and t != 3)"
        return
    top = K.top_field(b, **{**dict(strap=.118 if fem else .158), **neck, **g.get("top", {})}); import bmesh
    if st == "baby":
        brief = K.brief_field(b, waist=9, front=.70, back=.50, drop=.165); seat = lambda p: np.maximum(brief(p), np.minimum(.105 - np.abs(p[:, 0]), p[:, 2] - .70) * .85); f = K.both(top, seat); cut("Body", f, .006, tyg("Salvia", GREEN))
    else:
        blue = tyg("Bla", BLUE); hem = g.get("hem", .69); f = K.both(top, K.leg_field(b, hem))
        R[cut("Drakt", f, .004, blue)] = "t != 0 or n != 0"
        R[cut("Linne", K.both(top, lambda p: p[:, 2] - (B["waist"] - .16)), .004, blue)] = "t != 0 or n == 0"
        R[cut("Innershorts", K.leg_field(b, hem + .02, waist=B["waist"] - .075), .003, blue)] = "(t == 0 and n == 0) or (n == 2 and t != 3)"
    me = F["body"].data; bm = bmesh.new(); bm.from_mesh(me); p = np.array([v.co[:] for v in bm.verts]); full = f(p) > (.010 if st != "baby" else .003)          # nothing of a baby's skin stays under the suit, where it could show through
    W0 = F["W"]; q = F["co"]; near = F["skin"] & (np.abs(q[:, 0]) < .075) & (q[:, 2] < B["waist"] - .10) & (W0["pelvis"] > .25); chest = F["skin"] & (np.abs(q[:, 0]) < .11) & (q[:, 2] > B["waist"] + .02) & (q[:, 2] < B["sh"] - .11) & (W0["spine_02"] + W0["spine_03"] > .5)
    bad = (near | chest) & (f(q) <= .004)
    if bad.any(): raise SystemExit("STOP: the base garment of %s does not cover (%d points)" % (F["id"], int((f(q[near | chest]) <= .004).sum())))          # nothing is drawn unless young figures are covered
    if st != "baby": full &= (p[:, 2] > B["waist"] + .085) | (p[:, 2] < B["waist"] - .095)          # the midriff is skin, for a cropped top
    bmesh.ops.delete(bm, geom=[x for x in bm.faces if all(full[v.index] for v in x.verts) and x.material_index == len(me.materials) - 1], context="FACES"); bm.to_mesh(me); bm.free()


def garment(F, repo, part, name, colors, rule, gap=.0045):
    """One of the game's own garments, carried over to the figure by the same reshaping as its skin."""
    b = F["cfg"]["body"]; before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath="%s/public/assets/characters/modular/garments/%s__%s.glb" % (repo, part, b)); new = [o for o in bpy.data.objects if o not in before]
    for o in [o for o in new if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers)]:
        me = o.data; M = np.array(o.matrix_world); c0 = G.coords(me, "Basis") if me.shape_keys else G.coords(me); co = c0.copy(); keys = me.shape_keys.key_blocks.keys() if me.shape_keys else []
        for k, v in F["cfg"]["keys"].items():
            if k in keys and v: co += (G.coords(me, k) - c0) * v
        co = co @ M[:3, :3].T + M[:3, 3]; W = G.weights(o); co[:, 2] -= .040 if name == "Kjol" else 0; co = F["cfg"]["fit"](co, W, True) if F["cfg"].get("fit") else G.body_profile(co, W, F["cfg"], F["arm"]); co = G.keep_outside(co, F["full"], F["tris"], gap)
        if F["cfg"].get("fit") and name in ("Kjol", "Klanning", "Shorts"):          # skirts and shorts hang evenly over the hips
            ad = G.adjacency(me, c0); even = G.smooth(.70, .80, c0[:, 2]) * G.smooth(1.16, 1.08, c0[:, 2])
            for _ in range(3): co = PR.seams(co, W, F["cfg"], F["arm"], ad, np.ones(len(co), bool), even, G.relax, 60, even)
            if name == "Shorts":                            # close to the leg, no old hip shape left
                from mathutils.bvhtree import BVHTree
                T = BVHTree.FromPolygons([Vector(p) for p in F["full"]], F["tris"]); near = co.copy()
                for i, p in enumerate(co):
                    h, _, _, d = T.find_nearest(Vector(p)); near[i] = np.array(h) + (p - np.array(h)) * min(1, .013 / max(d, 1e-6))
                co = near * even[:, None] + co * (1 - even[:, None]); co = PR.seams(co, W, F["cfg"], F["arm"], ad, np.ones(len(co), bool), even, G.relax, 40, even)
            co = G.keep_outside(co, F["full"], F["tris"], gap)
        elif F["cfg"].get("fit"):                          # shoulders and collar
            ad = G.adjacency(me, c0); even = G.smooth(1.26, 1.34, c0[:, 2]) * G.smooth(.36, .30, np.abs(c0[:, 0])); co = PR.seams(co, W, F["cfg"], F["arm"], ad, np.ones(len(co), bool), even, G.relax, 50, even); co = G.keep_outside(co, F["full"], F["tris"], .011)
        if me.shape_keys: o.shape_key_clear()
        o.parent = None; o.matrix_world.identity(); me.vertices.foreach_set("co", co.ravel()); me.update()
        if "custom_normal" in me.attributes: me.attributes.remove(me.attributes["custom_normal"])
        me.shade_smooth(); o.name = me.name = F["id"] + "_" + name
        for i in range(len(me.materials)): me.materials[i] = S.matte("Tyg_%s_%d_%s" % (name, i, F["id"]), colors[min(i, len(colors) - 1)], .9)
        if name == "Klanning":                             # the skirt part's top edge is the belt of the design
            key = {}; w = [key.setdefault(tuple(np.round(p, 4)), len(key)) for p in c0]; par = list(range(len(key)))
            def root(i):
                while par[i] != i: par[i] = par[par[i]]; i = par[i]
                return i
            for e in me.edges: par[root(w[e.vertices[0]])] = root(w[e.vertices[1]])
            comp = np.array([root(i) for i in w]); z = c0 @ M[2, :3] + M[2, 3]; low = comp[int(np.argmin(z))]; top = z[comp == low].max(); me.materials.append(S.matte("Tyg_Skarp_" + F["id"], colors[2], .8)); k = len(me.materials) - 1
            for p in me.polygons:
                v = list(p.vertices)
                if comp[v[0]] == low and z[v].mean() > top - .034: p.material_index = k
        o.modifiers.clear(); a = o.modifiers.new("Armature", "ARMATURE"); a.object = F["arm"]
        for c in list(o.users_collection): c.objects.unlink(o)
        F["wear"].objects.link(o); F["rules"][o] = rule; new.remove(o)
    for o in new: bpy.data.objects.remove(o)


def wardrobe(F, repo):
    st = F["cfg"]["stage"]; i = list(FG.FIG).index(F["id"])
    if st == "baby": return
    pal = [((.80, .47, .36), (.25, .33, .42)), ((.86, .74, .46), (.30, .42, .38)), ((.74, .50, .55), (.27, .29, .40)), ((.56, .66, .62), (.45, .27, .30)), ((.83, .80, .74), (.33, .36, .47))][i % 5]
    white = (.86, .85, .82); garment(F, repo, "tee_crop", "Magtroja", [pal[0], white], "t != 1"); garment(F, repo, "skirt_aline", "Kjol", [pal[1], white], "n != 1 or t == 3", .007)
    garment(F, repo, "tshirt_crew", "Tshirt", [white, pal[0]], "t != 2"); garment(F, repo, "shorts_mid", "Shorts", [pal[1], white], "n != 2 or t == 3", .006); garment(F, repo, "dress_aline", "Klanning", [pal[0], white, pal[1]], "t != 3", .007)


def covers(F):
    """Skin under a game garment is masked while that garment is worn, and comes back when it is taken off."""
    from mathutils.bvhtree import BVHTree
    body = F["body"]; me = body.data; co = G.coords(me); no = np.empty(len(co) * 3); me.vertices.foreach_get("normal", no); no = no.reshape(-1, 3); key = {}; weld = np.array([key.setdefault(tuple(np.round(p, 5)), len(key)) for p in co]); E = np.array([e.vertices[:] for e in me.edges])
    for o, rule in F["rules"].items():
        name = o.name.split("_")[-1]
        if name not in ("Magtroja", "Tshirt", "Klanning", "Kjol", "Shorts"): continue
        T = BVHTree.FromPolygons([v.co for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons]); hit = np.zeros(len(key), bool); hit[weld] = True
        for i in range(len(co)):
            if T.ray_cast(Vector(co[i]) - Vector(no[i]) * .012, Vector(no[i]), .075)[0] is None: hit[weld[i]] = False
        for _ in range(2):                                 # keep a border of skin inside every opening
            h = hit[weld]; bad = E[h[E[:, 0]] != h[E[:, 1]]].ravel(); hit[weld[bad]] = False
        idx = [int(i) for i in np.nonzero(hit[weld])[0]]
        if not idx: continue
        g = body.vertex_groups.new(name="Dold_" + name); g.add(idx, 1.0, "REPLACE"); m = body.modifiers.new("Dold_" + name, "MASK"); m.vertex_group = g.name; m.invert_vertex_group = True; F.setdefault("masks", []).append((m, rule))
    a = body.modifiers.find("Armature"); body.modifiers.move(a, len(body.modifiers) - 1)


def switches(F):
    """Three numbers on the rig choose the clothes; every piece hides itself by its own rule."""
    a = F["arm"]; adult = F["cfg"]["stage"] in ("adult", "elder")
    if F["cfg"]["stage"] == "baby": return
    a["Topp"] = 0; a.id_properties_ui("Topp").update(min=0, max=3, description="0 underplagg, 1 magtröja, 2 T-shirt, 3 klänning")
    a["Nederdel"] = 0; a.id_properties_ui("Nederdel").update(min=0, max=2, description="0 underplagg, 1 kjol, 2 shorts")
    if adult: a["Underplagg"] = 0; a.id_properties_ui("Underplagg").update(min=0, max=1, description="0 som referensbilden, 1 annan modell")
    covers(F); jobs = [(o, p, r) for o, r in F["rules"].items() for p in ("hide_render", "hide_viewport")] + [(m, p, "not (%s)" % r) for m, r in F.get("masks", ()) for p in ("show_render", "show_viewport")]
    for o, path, rule in jobs:
        if True:
            d = o.driver_add(path).driver; d.type = "SCRIPTED"
            for n, prop in (("t", "Topp"), ("n", "Nederdel"), ("u", "Underplagg")):
                if n + " " in rule.replace("and ", "").replace("or ", "").replace("not ", ""):
                    v = d.variables.new(); v.name = n; v.type = "SINGLE_PROP"; v.targets[0].id = a; v.targets[0].data_path = '["%s"]' % prop
            d.expression = rule


def dress(F, t, n, u=0):
    if "Underplagg" in F["arm"]: F["arm"]["Underplagg"] = u
    if F["cfg"]["stage"] != "baby": F["arm"]["Topp"] = t; F["arm"]["Nederdel"] = n; F["arm"].update_tag(); bpy.context.view_layer.update()


def plane(F): F["body"].data.shade_smooth()


def place(F, x, y=0.0):
    sit = F["cfg"].get("pose") == "sit"
    G.pose(F["arm"], F["cfg"], bpy.context.view_layer, sit)
    if F["cfg"].get("sink"):
        pb = F["arm"].pose.bones["Head"]; pb.matrix = Matrix.Translation((0, F["cfg"].get("fwd", 0), -F["cfg"]["sink"])) @ pb.matrix; bpy.context.view_layer.update()
    p = G.evaluated(F["body"]); z = p[:, 2].min()
    for o in F["col"].all_objects:
        if o.type == "MESH" and o.parent is not F["arm"]: o.parent = F["arm"]; o.matrix_parent_inverse = Matrix()
    print("FIG LOW", F["id"], "lowest point %.1f px above the ground line" % ((z + F["cfg"].get("low", 0)) / F["cfg"].get("mpp", 1))); F["arm"].location = (x, y, -z); F["top"] = p[:, 2].max() - z


def studio(cycles=False):
    sc = bpy.context.scene; w = bpy.data.worlds.new("Studio"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.50, .50, .53, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .85
    for n, r, e, c in (("Huvudljus", (.82, .0, -.42), 2.3, (1, .975, .94)), ("Fyllnad", (1.15, 0, .75), .55, (.94, .97, 1)), ("Kantljus", (1.0, 0, 2.6), .7, (.93, .96, 1))):
        l = bpy.data.lights.new(n, "SUN"); l.energy = e; l.color = c; l.angle = .25; o = bpy.data.objects.new(n, l); o.rotation_euler = r; sc.collection.objects.link(o)
    c = bpy.data.cameras.new("Kamera"); o = bpy.data.objects.new("Kamera", c); sc.collection.objects.link(o); sc.camera = o; c.type = "ORTHO"; sc.view_settings.view_transform = "Standard"
    me = bpy.data.meshes.new("Golv"); q = 14; me.from_pydata([(-q, -q, 0), (q + 5, -q, 0), (q + 5, 3, 0), (-q, 3, 0), (-q, 4.2, .5), (q + 5, 4.2, .5), (-q, 4.6, 8), (q + 5, 4.6, 8)], [], [(0, 1, 2, 3), (3, 2, 5, 4), (4, 5, 7, 6)]); g = bpy.data.objects.new("Golv", me); sc.collection.objects.link(g); me.materials.append(S.matte("Bakgrund", (.70, .70, .715), 1.0)); me.shade_smooth(); g.hide_select = True
    if cycles:
        sc.render.engine = "CYCLES"; sc.cycles.samples = 160; sc.cycles.use_denoising = True; pr = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA"):
            try:
                pr.compute_device_type = kind; pr.get_devices()
                if any(d.type == kind for d in pr.devices):
                    for d in pr.devices: d.use = d.type == kind
                    sc.cycles.device = "GPU"; sc.cycles.denoiser = "OPTIX" if kind == "OPTIX" else sc.cycles.denoiser; print("GPU", kind, sc.cycles.denoiser); break
            except Exception as e: print("no", kind, e)
    else: sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 24
    return o


def shoot(cam, path, center, width, res, yaw=0, pitch=0):
    sc = bpy.context.scene; r = 8; a, q = math.radians(yaw), math.radians(pitch)
    d = Vector((math.sin(a) * math.cos(q), -math.cos(a) * math.cos(q), math.sin(q))); cam.location = Vector(center) + d * r; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = width; sc.render.resolution_x, sc.render.resolution_y = res; sc.render.filepath = path; bpy.ops.render.render(write_still=True)


def young_likeness(Fs, cam):
    """Hair and colours of the young figures after the boards; needs the finished, placed figures and the studio."""
    if not REFS: return
    sc = bpy.context.scene; keep = sc.render.engine; sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 24          # the same light as in the viewport
    def shot(path, x, row, w, h, z):
        mpp = F["cfg"]["mpp"]; shoot(cam, path, (x, 0, (FG.GROUND - row) * mpp), max(w, h) * mpp, (w * z, h * z))
    bpy.context.view_layer.update()
    for F in Fs:
        if F["id"] not in PR.SPEC: continue
        for q in Fs: q["col"].hide_render = q is not F
        LK.hair(F, REFS); LK.paint(F, REFS, shot)
    for q in Fs: q["col"].hide_render = False
    sc.render.engine = keep
