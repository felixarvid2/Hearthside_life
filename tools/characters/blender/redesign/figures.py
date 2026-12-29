"""Measured targets of the ten reference figures (Hearthside-Blender/references/{female,male}.png).

Face numbers are pixels in a square crop of the board, so they can be checked against the picture: `s` metres per pixel,
heights (y) grow downwards, widths are half widths from the face's centre line. `e` are absolute bone scales (the figure's
own size included), so the armature object itself stays at scale 1.
"""
F_MPP, M_MPP = 4.898316 / 2042, 5.007578 / 2042     # metres per board pixel


def face(crop, mpp, **k):
    k["s"] = crop / 400 * mpp
    return k


FACES = {
 "F_baby": face(110, F_MPP, hs=1.12, eye=(53, 218, 47, 26.5), brow=(24, 186, 57, 184, 88, 193, 9), nose=(255, 269, 24), mouth=(299, 34, 8), chin=360, half=(119, 118, 111, 82), ear=(153, 220, 304), crown=56),
 "F_child": face(135, F_MPP, hs=1.10, eye=(50, 187, 47, 18), brow=(20, 158, 60, 155, 87, 164, 10), nose=(233, 247, 22.5), mouth=(274, 34, 7.5), chin=338, half=(104, 102, 94, 63), ear=(153, 181, 266), crown=33),
 "F_teen": face(135, F_MPP, hs=1.10, eye=(51, 185, 42, 17), brow=(27, 156, 57, 150, 87, 162, 12), nose=(230, 245, 25), mouth=(276, 41, 9), chin=342, half=(100, 98, 90, 62), ear=(139, 183, 270), crown=35),
 "F_adult": face(145, F_MPP, hs=1.20, eye=(51, 180, 44, 14), brow=(27, 152, 57, 145, 85, 155, 12), nose=(225, 240, 27), mouth=(274, 45, 8), chin=347, half=(102, 100, 98, 78), ear=(133, 188, 268), crown=30),
 "F_elder": face(145, F_MPP, hs=1.20, eye=(49, 182, 40, 12), brow=(22, 150, 50, 146, 80, 155, 11), nose=(222, 240, 33), mouth=(272, 45, 7), chin=345, half=(105, 108, 107, 86), ear=(141, 200, 276), crown=35),
 "M_baby": face(110, M_MPP, hs=1.15, eye=(54, 250, 47, 26.5), brow=(27, 214, 59, 212, 92, 220, 10), nose=(289, 303, 24.5), mouth=(327, 33, 8), chin=385, half=(121, 120, 113, 85), ear=(158, 249, 332), crown=84),
 "M_child": face(135, M_MPP, hs=1.12, eye=(49, 210, 46, 20), brow=(19, 179, 58, 177, 87, 186, 11), nose=(253, 267, 22.5), mouth=(292, 34, 7.5), chin=356, half=(101, 100, 92, 64), ear=(151, 218, 301), crown=48),
 "M_teen": face(140, M_MPP, hs=1.12, eye=(49, 189, 42, 19), brow=(24, 160, 54, 154, 85, 165, 14), nose=(230, 246, 26), mouth=(271, 37, 9), chin=340, half=(100, 98, 92, 64), ear=(132, 192, 270), crown=40),
 "M_adult": face(145, M_MPP, hs=1.20, eye=(46, 170, 42, 16), brow=(20, 145, 50, 139, 82, 148, 15), nose=(212, 230, 30), mouth=(257, 43, 8), chin=335, half=(100, 99, 96, 79), ear=(128, 175, 260), crown=30),
 "M_elder": face(145, M_MPP, hs=1.20, eye=(48, 173, 40, 13), brow=(20, 148, 50, 143, 80, 149, 15), nose=(217, 233, 33), mouth=(268, 45, 7), chin=335, half=(100, 102, 101, 82), ear=(137, 185, 270), crown=40),
}


def bones(hs, neck, torso, hips, sho, ua, fa, hand, th, shin, foot):
    e = dict(root=1.0, pelvis=hips, spine_01=torso, spine_02=torso, spine_03=torso, neck_01=neck, Head=hs)
    for s in "lr":
        e.update({"clavicle_" + s: sho, "upperarm_" + s: ua, "lowerarm_" + s: fa, "hand_" + s: hand,
                  "thigh_" + s: th, "calf_" + s: shin, "foot_" + s: foot})
    return e


# keys: shape-key mix of the source body. torso: (rest height, width factor, depth factor). limbs: (t along the bone, girth factor).
# relax: extra smoothing passes of the adult's muscle relief. bumps: (centre xyz, radius xyz, push xyz) in rest space.
Y = dict(young=1.0, build2=0.0, weight=0.0)
FIG = {
 "F_baby": dict(body="ubc_female", stage="baby", keys=Y, e=bones(1.12, .46, .50, .60, .52, .44, .42, .46, .37, .34, .44), pose="sit"),
 "F_child": dict(body="ubc_female", stage="child", keys=Y, e=bones(1.10, .67, .85, .70, .68, .74, .74, .80, .655, .655, .74)),
 "F_teen": dict(body="ubc_female", stage="teen", keys=dict(young=.7, build2=.3, weight=0), e=bones(1.10, .86, .915, .84, .84, .94, .93, .94, .875, .875, .90)),
 "F_adult": dict(body="ubc_female", stage="adult", keys=dict(young=0, build2=.8, weight=.15), e=bones(1.20, .95, 1.02, .96, 1.05, .95, .94, .97, .925, .925, .96)),
 "F_elder": dict(body="ubc_female", stage="elder", keys=dict(young=0, build2=1.0, weight=.7), e=bones(1.20, .88, .98, .97, 1.08, .98, .96, .98, .85, .85, .96)),
 "M_baby": dict(body="ubc_male", stage="baby", keys=Y, e=bones(1.15, .46, .48, .60, .46, .42, .40, .44, .37, .34, .44), pose="sit"),
 "M_child": dict(body="ubc_male", stage="child", keys=Y, e=bones(1.12, .68, .85, .72, .56, .70, .69, .74, .645, .645, .74)),
 "M_teen": dict(body="ubc_male", stage="teen", keys=dict(young=.7, build2=.5, weight=0), e=bones(1.12, .86, .932, .88, .74, .87, .87, .89, .87, .87, .90)),
 "M_adult": dict(body="ubc_male", stage="adult", keys=dict(young=0, build2=.62, weight=0), e=bones(1.20, .99, 1.01, .97, .90, .90, .91, .93, .93, .93, .97)),
 "M_elder": dict(body="ubc_male", stage="elder", keys=dict(young=0, build2=1.0, weight=.5), e=bones(1.20, .95, .98, .97, .90, .92, .92, .94, .86, .86, .97)),
}
BOARD_X = {"F_baby": 194, "F_child": 492, "F_teen": 873, "F_adult": 1297, "F_elder": 1761, "M_baby": 193, "M_child": 491, "M_teen": 871, "M_adult": 1293, "M_elder": 1760}
GROUND = 747

STAND = lambda a: (("upperarm", "Y", a - 5, 1), ("lowerarm", "Y", 6, 1), ("hand", "Y", 4, 1), ("thigh", "Y", -2.5, 1), ("calf", "Y", .4, 1), ("foot", "Y", 2.1, 1))
ARM = dict(F_baby=30, F_child=51, F_teen=58, F_adult=56, F_elder=59, M_baby=30, M_child=55, M_teen=59, M_adult=60, M_elder=61)
CHINW = dict(F_baby=38, F_child=29, F_teen=36, F_adult=42, F_elder=47, M_baby=42, M_child=31, M_teen=38, M_adult=47, M_elder=47)      # half width of the chin's lower edge, px
IRIS = dict(F_baby=13.6, F_child=10.8, F_teen=12, F_adult=10.5, F_elder=9.5, M_baby=14.2, M_child=11.9, M_teen=12, M_adult=10, M_elder=9.5)   # radius, px
DROOP = dict(F_baby=.5, F_child=1, F_teen=1.5, F_adult=1, F_elder=3, M_baby=.5, M_child=1, M_teen=2, M_adult=1, M_elder=3)
DOME = dict(F_baby=1.10, F_child=1.05, F_teen=1.06, F_adult=1.02, F_elder=1.02, M_baby=1.11, M_child=1.05, M_teen=1.06, M_adult=1.02, M_elder=1.02)
SIT = (("upperarm", "Y", 28, 1), ("upperarm", "Z", -14, 1), ("lowerarm", "Y", 2, 1), ("hand", "Y", 2, 1), ("thigh", "X", -84, 0), ("thigh", "Z", 52, 1), ("calf", "Z", -80, 1), ("calf", "X", -4, 0), ("foot", "X", 14, 0), ("foot", "Z", 18, 1))
LIMB = lambda th, ca, ua, fa: dict(thigh=[(0, th[0]), (.4, th[1] * 1.03), (1, th[2] * .89)], calf=[(0, ca[0] * .87), (.28, ca[1] * .97), (.62, ca[1] * .87), (1, ca[2] * .84)], upperarm=[(0, ua[0]), (.5, ua[1]), (1, ua[2])], lowerarm=[(0, fa[0]), (.3, fa[1]), (1, fa[2])])
TRAPS = (((.085, .075, 1.535), (.055, .07, .05), (-.004, .0, -.030)),)
MORE = {
 "F_baby": dict(relax=20, face_relax=70, neck=(1.15, 1.1), torso=[(1.42, 1.05, 1.0, .03), (1.30, 1.12, 1.05, .0), (1.15, 1.45, 1.35, -.01), (1.02, 1.32, 1.2, .02), (.90, 1.15, 1.0, .04)],
    limbs=LIMB((1.35, 1.5, 1.45), (1.4, 1.4, 1.45), (1.5, 1.6, 1.5), (1.5, 1.6, 1.35)), bumps=(((0, -.10, 1.10), (.12, .08, .12), (0, -.022, 0)),),
    depth=dict(nose=.0, bridge=.0, brow=.004, cheek=-.006, chin=.002, mouth=.004, forehead=-.008, back=.006)),
 "F_child": dict(relax=14, face_relax=45, neck=(.88, .92), torso=[(1.42, 1.0, 1.0, .03), (1.30, 1.06, 1.0, 0), (1.15, 1.14, 1.05, 0), (1.02, 1.05, 1.0, .02), (.88, 1.0, .95, .04)],
    limbs=LIMB((1.0, 1.05, 1.10), (1.12, 1.12, 1.12), (1.15, 1.15, 1.1), (1.1, 1.15, 1.1)), depth=dict(nose=.0, bridge=.0, brow=.003, cheek=-.003, chin=-.001, mouth=.002, forehead=-.004)),
 "F_teen": dict(relax=8, face_relax=18, neck=(.89, .94), torso=[(1.42, 1.0, 1.0, .03), (1.30, 1.0, .97, 0), (1.15, 1.08, 1.02, 0), (1.02, 1.07, 1.0, .02), (.88, 1.05, .97, .04)],
    limbs=LIMB((1.05, 1.08, 1.12), (1.13, 1.14, 1.12), (1.1, 1.12, 1.1), (1.1, 1.14, 1.1)), depth=dict(nose=.0, bridge=.0, brow=.001, chin=-.002)),
 "F_adult": dict(relax=3, neck=(.91, .93), torso=[(1.42, 1.0, 1.0, .03), (1.32, 1.03, 1.0, 0), (1.23, 1.08, 1.0, 0), (1.14, 1.15, 1.06, 0), (1.07, 1.17, 1.05, .01), (.98, 1.14, 1.0, .03), (.88, 1.08, 1.0, .03)],
    limbs=LIMB((1.10, 1.14, 1.18), (1.18, 1.18, 1.14), (1.18, 1.2, 1.15), (1.16, 1.18, 1.1)), depth=dict(brow=-.002, nose=-.004, bridge=-.003, chin=-.002)),
 "F_elder": dict(relax=8, face_relax=6, neck=(.98, 1.0), torso=[(1.42, 1.06, 1.05, .03), (1.30, 1.12, 1.05, 0), (1.22, 1.24, 1.12, 0), (1.13, 1.50, 1.28, 0), (1.05, 1.36, 1.18, .01), (.96, 1.20, 1.04, .03), (.88, 1.12, 1.0, .03)],
    limbs=LIMB((1.16, 1.24, 1.24), (1.22, 1.2, 1.14), (1.32, 1.34, 1.2), (1.22, 1.24, 1.14)), bumps=(((0, -.10, 1.09), (.13, .07, .09), (0, -.020, -.004)), ((.075, -.13, 1.30), (.06, .06, .05), (0, .004, -.020))),
    depth=dict(brow=-.002, nose=-.004, bridge=-.001, chin=-.001, cheek=.002)),
 "M_baby": dict(relax=26, face_relax=70, neck=(1.0, 1.0), torso=[(1.46, .95, 1.0, .03), (1.36, .92, .9, .0), (1.18, 1.30, 1.25, -.01), (1.04, 1.30, 1.2, .02), (.90, 1.20, 1.0, .04)],
    limbs=LIMB((1.35, 1.5, 1.45), (1.4, 1.4, 1.45), (1.4, 1.5, 1.45), (1.5, 1.55, 1.35)), bumps=TRAPS + (((0, -.10, 1.12), (.12, .08, .12), (0, -.022, 0)),),
    depth=dict(nose=.0, bridge=.0, brow=.005, cheek=-.006, chin=.003, mouth=.004, forehead=-.008, back=.006)),
 "M_child": dict(relax=18, face_relax=45, neck=(.77, .84), torso=[(1.48, .92, .95, .03), (1.38, .84, .85, .01), (1.28, .86, .86, 0), (1.17, 1.02, 1.0, 0), (1.04, 1.06, 1.0, .02), (.90, 1.03, .97, .03)],
    limbs=LIMB((1.05, 1.02, 1.08), (1.10, 1.10, 1.12), (.98, 1.04, 1.06), (1.08, 1.10, 1.06)), bumps=TRAPS, depth=dict(nose=.0, bridge=.0, brow=.005, cheek=-.003, chin=-.002, mouth=.002, forehead=-.003)),
 "M_teen": dict(relax=10, face_relax=18, neck=(.80, .86), torso=[(1.48, .95, .95, .03), (1.38, .82, .88, .01), (1.28, .82, .88, 0), (1.17, .96, .95, 0), (1.04, 1.03, .98, .02), (.90, 1.03, .97, .03)],
    limbs=LIMB((1.05, 1.05, 1.10), (1.10, 1.12, 1.12), (1.0, 1.04, 1.06), (1.06, 1.08, 1.04)), bumps=TRAPS, depth=dict(nose=.0, bridge=.0, brow=.003, chin=-.003)),
 "M_adult": dict(relax=1, neck=(.82, .87), torso=[(1.44, 1.0, 1.0, .02), (1.32, .96, 1.0, 0), (1.18, 1.12, 1.03, 0), (1.06, 1.12, 1.02, .02), (.95, 1.08, 1.0, .03), (.86, 1.05, 1.0, .03)],
    limbs=LIMB((1.05, 1.08, 1.12), (1.12, 1.14, 1.10), (1.04, 1.06, 1.06), (1.06, 1.08, 1.04)), depth=dict(nose=-.004, bridge=-.003)),
 "M_elder": dict(relax=10, face_relax=6, neck=(.88, .92), torso=[(1.46, 1.0, 1.0, .02), (1.32, 1.0, 1.0, 0), (1.18, 1.34, 1.2, 0), (1.07, 1.30, 1.15, .01), (.97, 1.16, 1.03, .03), (.86, 1.08, 1.0, .03)],
    limbs=LIMB((1.08, 1.08, 1.12), (1.14, 1.12, 1.10), (1.04, 1.02, 1.04), (1.02, 1.04, 1.02)), bumps=(((0, -.11, 1.13), (.15, .09, .11), (0, -.055, -.006)),), depth=dict(nose=-.005, bridge=-.002, cheek=.003, brow=-.001)),
}
for _k, _v in MORE.items():
    FIG[_k].update(_v); FIG[_k]["pose_stand"] = STAND(ARM[_k]); FIG[_k]["sink"] = 0; FIG[_k]["bumps"] = tuple(FIG[_k].get("bumps", ())) + (((((.115, .055, 1.45), (.07, .07, .05), (0, 0, .013)),) if _k[0] == "F" else (((.135, .06, 1.50), (.08, .07, .05), (0, 0, .012)),)) if ("adult" in _k or "elder" in _k) else ()); f_ = FACES[_k]; f_["nose"] = (*f_["nose"][:2], f_["nose"][2] * (1.0 if "baby" in _k or "child" in _k else 1.10)); f_["brow"] = (*f_["brow"][:3], f_["brow"][3] + (0 if "baby" in _k or "child" in _k else 3), *f_["brow"][4:6], f_["brow"][6] * 1.15); f_["half"] = (*f_["half"][:3], f_["half"][3] * (1.0 if "adult" in _k or "elder" in _k else 1.08))
    FACES[_k].update(chinw=CHINW[_k], iris=IRIS[_k], droop=DROOP[_k], dome=DOME[_k]); FIG[_k]["pose_sit"] = SIT

FIG["F_child"]["cut"] = dict(top=dict(neck=(.084, .064, .05))); FIG["F_teen"]["cut"] = dict(hem=.728, top=dict(neck=(.086, .064, .05)))
FIG["M_child"]["cut"] = dict(hem=.712, top=dict(neck=(.104, .074, .05), sx=.180)); FIG["M_teen"]["cut"] = dict(hem=.739, top=dict(neck=(.106, .072, .05), sx=.182))
FIG["F_baby"]["cut"] = dict(top=dict(neck=(.084, .070, .05))); FIG["M_baby"]["cut"] = dict(top=dict(neck=(.104, .080, .05), sx=.184))
