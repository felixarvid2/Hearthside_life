"""The whole job: ten figures, their clothes, a studio, checks, renders and the .blend.

blender -b --factory-startup --python make_scene.py -- --src <dir with ubc_*_keyed.blend> --repo <repository> --out <file.blend> [--shots <dir>] [--tex 2048]
See README.md for how the keyed bodies are made.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy, itertools, json
import numpy as np
from build import *
import hair

README = """HEARTHSIDE - TIO FIGURER
Byt klader: markera figurens rigg (t.ex. F_adult_Rigg) > Object Properties > Custom Properties.
  Topp        0 underplagg  1 magtroja  2 T-shirt  3 klanning
  Nederdel    0 underplagg  1 kjol      2 shorts
  Underplagg  0 som referensen  1 annan modell (vuxna och aldre)
Varje plagg ar ett eget objekt i samlingen <figur>_Klader. Inget plagg ar malat pa huden.
Barn och tonaringar har alltid ett tackande basplagg; huden darunder finns inte i filen.
Riggens viloposition ar spelets. Aldern ligger som benskalor i Pose Mode, precis som i spelet.
Attributet SpelVertex ger varje hudpunkts index i spelets ursprungliga kroppsnat.
"""
T0 = __import__("time").time(); bpy.ops.wm.read_homefile(use_empty=True); root = bpy.context.scene.collection; Fs = []
for g in ("F", "M"):
    top = collection("Kvinnlig" if g == "F" else "Manlig", root); mp = FG.F_MPP if g == "F" else FG.M_MPP
    for fid in [f for f in FG.FIG if f[0] == g]:
        F = figure(fid, top); F["marks"] = (.112, 1.364) if fid == "M_adult" else (.116, 1.366); F["navel"] = {"F_adult": 1.08, "F_elder": 1.065}.get(fid, 1.13); plane(F)
        S.finish(F, S.LOOK[fid], int(A.get("tex", 2048))); base_layer(F); wardrobe(F, A["repo"]); F["plain"] or S.brows(F, S.LOOK[fid]["brow"], F["col"]); hair.make(F, F["col"]); switches(F)
        print("T", round(__import__("time").time() - T0)); place(F, (FG.BOARD_X[fid] - 1297) * mp + (0 if g == "F" else 5.2)); Fs.append(F); print("FIG", fid, round(F["top"], 3), len(F["body"].data.polygons))
# ---- checks
report = {}
for F in Fs:
    b = F["cfg"]["body"]
    with bpy.data.libraries.load(os.path.join(A["src"], b + "_keyed.blend")) as (s, d): d.armatures = ["Armature"] if "Armature" in s.armatures else s.armatures[:1]
    ref = d.armatures[0]; err = max((x.matrix_local - F["arm"].data.bones[x.name].matrix_local).to_translation().length for x in ref.bones); same = [x.name for x in ref.bones] == [x.name for x in F["arm"].data.bones]; bpy.data.armatures.remove(ref)
    bad = []; st = F["cfg"]["stage"]
    if st != "baby":
        for t, n, u in itertools.product(range(4), range(3), range(2 if "Underplagg" in F["arm"] else 1)):
            dress(F, t, n, u); on = {o.name.split("_")[-1] for o in F["rules"] if not o.hide_render and not o.hide_viewport}
            up = on & {"Drakt", "Linne", "Topp", "Magtroja", "Tshirt", "Klanning"}; low = on & {"Drakt", "Innershorts", "Shorts", "Trosa", "Boxer", "Trunks", "Kalsong"}
            if (not up and not (b == "ubc_male" and st in ("adult", "elder"))) or not low or len(up) > 1 or len(low) > 1: bad.append((t, n, u, sorted(on)))
            want = {"Dold_" + x for x in on}; got = {m.name for m in F["body"].modifiers if m.type == "MASK" and m.show_render}; allm = {m.name for m in F["body"].modifiers if m.type == "MASK"}
            if got != want & allm: bad.append(("mask", t, n, u, sorted(got)))
        dress(F, 0, 0, 0)
    report[F["id"]] = dict(height=round(F["top"], 3), bones=len(F["arm"].data.bones), rest_error=round(err, 7), same_bones=same, bad=bad)
print("CHECK", json.dumps(report))
cam = studio("shots" in A)
for F in Fs: dress(F, 0, 0, 0)
young_likeness(Fs, cam)          # baby, child and teen: hair and colours after the boards (needs --refs)
t = bpy.data.texts.new("LAS_MIG"); t.write(README)
if "refs" in A:
    rc = collection("Referens", root)
    for g, n in (("F", "female"), ("M", "male")):
        mp = FG.F_MPP if g == "F" else FG.M_MPP; im = bpy.data.images.load(os.path.join(A["refs"], n + ".png")); im.pack(); e = bpy.data.objects.new("REF_" + n, None); e.empty_display_type = "IMAGE"; e.data = im; e.empty_display_size = 2042 * mp; e.rotation_euler = (math.pi / 2, 0, 0); e.location = ((0 if g == "F" else 5.2) + (1021 - 1297) * mp, 2.6, (747 - 385) * mp + 2.05); rc.objects.link(e)
x0 = 2.0; cam.location = (x0, -9, 1.0); cam.rotation_euler = (math.pi / 2, 0, 0); cam.data.ortho_scale = 10.4; bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 2600, 660
arm0 = next(F for F in Fs if F["id"] == "F_adult")["arm"]; bpy.context.view_layer.objects.active = arm0; arm0.select_set(True)
for scr in bpy.data.screens:
    for ar in scr.areas:
        if ar.type == "VIEW_3D": sp = ar.spaces[0]; sp.shading.type = "MATERIAL"; sp.shading.use_scene_lights = sp.shading.use_scene_world = True; sp.region_3d.view_perspective = "CAMERA"; sp.overlay.show_bones = False
bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=A["out"], compress=True); print("SAVED", A["out"])
if "shots" in A:
    os.makedirs(A["shots"], exist_ok=True)

    def board(name, wide=2042, cx=1021, res=(2042, 770), yaw=0):
        for g, o in (("F", 0), ("M", 5.2)):
            mp = FG.F_MPP if g == "F" else FG.M_MPP; shoot(cam, os.path.join(A["shots"], name + "_" + g + ".png"), (o + (cx - 1297) * mp, 0, (747 - 385) * mp), wide * mp, res, yaw)
    board("referensplagg")
    for name, k in (("magtroja_kjol", (1, 1, 0)), ("tshirt_shorts", (2, 2, 0)), ("klanning", (3, 0, 0)), ("andra_underplagg", (0, 0, 1))):
        for F in Fs: dress(F, *k)
        board(name)
    for F in Fs: dress(F, 0, 0, 0)
    for F in Fs:
        for q in Fs: q["col"].hide_render = q is not F
        L = F["arm"].location; h = FG.FACES[F["id"]]["hs"]
        for n, y in (("fram", 0), ("snett", 35), ("sida", 90)): shoot(cam, os.path.join(A["shots"], "ansikte_%s_%s.png" % (F["id"], n)), (L.x, 0, F["top"] - .125 * h * (.85 if "baby" in F["id"] else 1)), .30 * h, (480, 480), y)
print("DONE")
