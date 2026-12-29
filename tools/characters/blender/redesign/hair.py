"""Hair as a few distinct, beveled masses over a closed cap. Own objects on the Head bone, tintable per figure."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector
import geometry as G, surface as S


class Scalp:
    def __init__(self, F):
        self.T = S.skin_tree(F); self.C = Vector((0, .014, F["H"].eye[2] + .022)); self.V = []; self.Q = []; self.tone = []; self.rng = np.random.default_rng(sum(map(ord, F["id"])))

    def d(self, az, el):
        a, e = math.radians(az), math.radians(el); return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))

    def at(self, az, el, lift=0.0):
        """A point over the scalp. az 0 is the forehead, 90 the figure's left; el 0 is ear height, 90 the crown."""
        d = self.d(az, el); h = self.T.ray_cast(self.C + d * .4, -d); p = h[0] if h[0] else self.C + d * .09
        if abs(az) % 360 > 55 and abs(az) % 360 < 125 and el < 12:            # over the ear, not on its rim
            q = self.C + d * .088; p = q if (p - self.C).length > .088 else p
        return p + d * lift

    def lock(self, pts, w, th=.007, tip=.12, root=.75, twist=0.0, tone=None):
        """A tapered strip with a raised ridge; pts are points in space."""
        P = [Vector(p) for p in pts]; F2 = []
        for i in range(len(P) - 1): F2 += [P[i], (P[i] + P[i + 1]) / 2]
        P = F2 + [P[-1]]; P = [P[0]] + [(P[i - 1] + P[i] * 2 + P[i + 1]) / 4 for i in range(1, len(P) - 1)] + [P[-1]]; n = len(P); b = len(self.V)
        for i, p in enumerate(P):
            t = i / (n - 1); tan = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized(); out = p - self.C; out.z *= .55; out = (out - tan * out.dot(tan)).normalized(); side = tan.cross(out)
            k = (root + (1 - root) * min(t / .3, 1)) if t < .55 else 1 - (1 - tip) * ((t - .55) / .45) ** 1.5; a = twist * t; sd = side * math.cos(a) + out * math.sin(a); up = out * math.cos(a) - side * math.sin(a); W = w * k * .5; H = th * (.55 + .45 * k)
            for x, y in ((-1, -.35), (-.42, .85), (.30, 1.0), (1, -.25), (0, -.8)): self.V.append(p + sd * (W * x) + up * (H * y))
        q0 = len(self.Q)
        for i in range(n - 1):
            for k in range(5): self.Q.append([b + i * 5 + k, b + i * 5 + (k + 1) % 5, b + (i + 1) * 5 + (k + 1) % 5, b + (i + 1) * 5 + k])
        self.Q += [[b + k for k in range(5)][::-1], [b + (n - 1) * 5 + k for k in range(5)]]; self.tone += [self.rng.uniform(-1, 1) if tone is None else tone] * (len(self.Q) - q0)

    def cap(self, line, lift, n=26, rows=6, rough=.0, edge=-.003):
        """The closed underlayer: from the hairline (az, el pairs) to the crown."""
        az = np.linspace(0, 360, n, endpoint=False); L = np.interp(az, *zip(*line)); b = len(self.V); q0 = len(self.Q); f = lift if callable(lift) else (lambda a, t: lift)
        for r in range(rows):
            t = r / rows
            for i, a in enumerate(az):
                e = L[i] + (90 - L[i]) * t; self.V.append(self.at(a + (180 / n if r % 2 else 0), e, (edge if r == 0 else f(a, t)) + (self.rng.uniform(-rough, rough) if r else 0)))
        self.V.append(self.at(180, 89, f(0, 1))); top = len(self.V) - 1
        for r in range(rows - 1):
            for i in range(n):
                a, c, d, e = b + r * n + i, b + r * n + (i + 1) % n, b + (r + 1) * n + (i + 1) % n, b + (r + 1) * n + i
                self.Q += [[a, c, e], [c, d, e]] if r % 2 == 0 else [[a, d, e], [a, c, d]]
        for i in range(n): self.Q.append([b + (rows - 1) * n + i, b + (rows - 1) * n + (i + 1) % n, top])
        self.tone += list(self.rng.uniform(-.6, .1, len(self.Q) - q0))

    def path(self, a, b, lift, n=4, bow=0.0, end=None):
        """Points from (az, el) a to b over the scalp; bow lifts the middle."""
        out = []
        for i in range(n):
            t = i / (n - 1); l = lift + bow * math.sin(math.pi * t) + ((end - lift) * t * t if end is not None else 0); out.append(self.at(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, l))
        return out

    def object(self, F, rgb, col, name="Hår"):
        me = bpy.data.meshes.new(F["id"] + "_" + name); me.from_pydata([tuple(v) for v in self.V], [], self.Q); o = bpy.data.objects.new(me.name, me); col.objects.link(o)
        a = me.attributes.new("Ton", "FLOAT", "FACE"); a.data.foreach_set("value", np.array(self.tone, np.float32)); me.shade_flat()
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        m = S.matte("M_Hair_" + F["id"], rgb, .78); nt = m.node_tree; b = nt.nodes["Principled BSDF"]; at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "Ton"; mp = nt.nodes.new("ShaderNodeMapRange"); mp.inputs["From Min"].default_value = -1; mp.inputs["To Min"].default_value = .72; mp.inputs["To Max"].default_value = 1.30
        mx = nt.nodes.new("ShaderNodeVectorMath"); mx.operation = "SCALE"; mx.inputs[0].default_value = b.inputs["Base Color"].default_value[:3]; nt.links.new(at.outputs["Fac"], mp.inputs[0]); nt.links.new(mp.outputs[0], mx.inputs["Scale"]); nt.links.new(mx.outputs[0], b.inputs["Base Color"]); me.materials.append(m); S.bind(F, o); return o


HL = [(0, 36), (22, 38), (42, 30), (58, 14), (72, 2), (88, 6), (100, 4), (112, -14), (140, -30), (180, -34), (220, -30), (248, -14), (260, 4), (272, 6), (288, 2), (302, 14), (318, 26), (338, 32), (360, 36)]


BURN = [(0, 36), (20, 37), (34, 28), (46, 12), (55, -4), (64, -14), (74, -12), (84, 2), (100, 4), (112, -14), (140, -30), (180, -34), (220, -30), (248, -14), (260, 4), (276, 2), (286, -12), (296, -14), (305, -4), (314, 12), (326, 26), (340, 33), (360, 36)]          # with sideburns in front of the ears


def sides(h, r, lift, w, down, up=48, back=-34, n=13, end=None, th=.0075):
    """Combed-down locks round the sides and the back; down is where they stop over the ears."""
    for i in range(n):
        a = 62 + (298 - 62) * i / (n - 1); d = min(abs(a - 90), abs(a - 270)); e = down if d < 26 else (back if 125 < a < 235 else (down + back) / 2 if 112 < a < 248 else down - 7)
        h.lock(h.path((a + r.uniform(-4, 4), up + r.uniform(-5, 9)), (a + (6 if a < 180 else -6) + r.uniform(-4, 4), e + r.uniform(-4, 3)), lift, 4, .004, end), w * r.uniform(1.0, 1.35), th, tip=.22)


def short_swept(F, vol, spike, fringe, w=.034, line=HL):
    """Side parting on the figure's left, the front swept across the forehead (adults, teen and child on the short-haired sheets)."""
    h = Scalp(F); r = h.rng; h.cap(line, lambda a, t: vol * (.35 + .65 * min(1, t * 2.2)), rough=.002); sides(h, r, vol * .55, w, 4, end=vol * .55 + spike * .35)
    for i in range(6):                                     # crown, laid back from the front
        a = -75 + i * 34; h.lock(h.path((24 + r.uniform(-6, 6), 74), (a - 95, 38 + r.uniform(-5, 8)), vol * .95, 4, .006, vol + spike * .5), w * 1.15, .009)
    for i in range(4): h.lock(h.path((34, 78 - i * 5), (52 + i * 15, 24 - i * 3), vol * .7, 4, .004, vol * .55 + spike * .2), w * .9, .008)
    for i, (a0, a1, e1) in enumerate(fringe):               # the fringe, back row first
        h.lock(h.path((a0, 66 - i * 2.0), (a1, e1), vol * .95, 5, .010, vol * .7 + spike * r.uniform(.7, 1.2)), w * (1.15 - .04 * i), .010, tip=.10)
    if spike > .015:                                       # loose tufts on top for the younger ones
        for i in range(9):
            a = -80 + i * 42; h.lock(h.path((a + 46, 72), (a, 40 + r.uniform(-6, 12)), vol * 1.05, 4, .008, vol + spike * r.uniform(.7, 1.3)), w * .8, .009, tip=.08, twist=r.uniform(-.5, .5))
    return h


def bob(F, rgb, col):
    """Chin-long, parted on the figure's left, tucked behind the ears."""
    h = Scalp(F); r = h.rng; H = F["H"]; low = H.s["menton"] + .004; h.cap([(a, e if a < 60 or a > 300 else e - 3) for a, e in HL], lambda a, t: .008 * (.35 + .65 * min(1, t * 2)), rough=.0015)
    for off, w, n, k in ((.002, .054, 11, 1.06), (.010, .058, 10, 1.14)):
        for i in range(n):
            a = 107 + (253 - 107) * (i + (.5 if n == 10 else 0)) / 10; p = [h.at(a, 68, .009), h.at(a, 42, .013 + off * .5), h.at(a, 18, .014 + off)]; q = h.C + h.d(a, 0) * (.096 + off); c = Vector((0, .02, 0)); z1 = low + r.uniform(-.004, .007)
            for z, m in ((h.C.z - .030, k * .98), ((h.C.z + z1) / 2 - .012, k * 1.06), (z1 + .014, k * 1.02), (z1, k * .93)): v = c + (Vector((q.x, q.y, 0)) - c) * m; p.append(Vector((v.x, v.y + (.014 if i in (0, n - 1) else 0), z)))
            h.lock(p, w * r.uniform(.95, 1.12), .012, tip=.50, root=.6)
    for i, (a0, a1, e1) in enumerate(((20, -92, 8), (22, -78, -1), (24, -64, 0), (24, -50, 3), (24, -36, 8), (22, -22, 13), (22, -8, 19), (22, 6, 27))): h.lock(h.path((a0, 72 - i * 1.5), (a1, e1), .010, 5, .007, .010), .046, .010, tip=.35)
    for i in range(5): h.lock(h.path((26, 78 - i * 6), (54 + i * 11, 10 - i * 2), .013, 4, .008, .009), .040, .010, tip=.4)
    return h.object(F, rgb, col)


def tousled(F, rgb, col):
    """Short, thick, wavy tufts in rows that lie on each other, swept over the forehead from the figure's left."""
    h = Scalp(F); r = h.rng; h.cap(BURN, lambda a, t: .011 * (.4 + .6 * min(1, t * 2.2)), rough=.002)
    for el, n, lift, a0, a1 in ((14, 13, .007, 70, 290), (32, 13, .012, 52, 308), (50, 11, .014, 30, 330), (68, 9, .012, 0, 330)):
        for i in range(n):
            a = a0 + (a1 - a0) * i / (n - 1) + r.uniform(-5, 5); d = min(abs(a - 90), abs(a - 270)); e1 = (el - 26) if d > 28 else max(el - 20, 1); sw = -20 if 180 < a or a < 40 else 16
            h.lock(h.path((a - sw * .4, el + 18), (a + sw * .6, e1 + r.uniform(-4, 4)), lift, 4, .006, lift + (r.uniform(.002, .006) if el < 40 else r.uniform(.004, .018))), .042 * r.uniform(.9, 1.15), .011, tip=.22, twist=r.uniform(-.25, .25))
    for i, (a0, a1, e1) in enumerate(((22, -74, 6), (24, -60, 7), (26, -46, 9), (24, -31, 14), (24, -16, 17), (24, -2, 21), (24, 12, 28))): h.lock(h.path((a0, 70 - i * 1.5), (a1, e1 + r.uniform(-2, 2)), .019, 5, .009, .013), .044, .011, tip=.20)
    for a in (70, 78, 282, 290): h.lock(h.path((a, 24), (a, -10), .004, 4, .003, .003), .022, .007, tip=.30)          # in front of the ears
    for i in range(3): h.lock(h.path((28, 76 - i * 7), (52 + i * 12, 22 - i * 5), .014, 4, .006, .012), .038, .010, tip=.25)
    return h.object(F, rgb, col)


def gathered(F, rgb, col):
    """Combed back into a low ponytail that hangs over the figure's right shoulder."""
    h = Scalp(F); r = h.rng; line = [(a, e + (2 if a < 50 or a > 310 else 0)) for a, e in BURN]; h.cap(line, lambda a, t: .012 * (.4 + .6 * min(1, t * 2)), rough=.0015); g = (192, -20)
    for i, (a0, a1, e1) in enumerate(((16, -84, 10), (18, -72, 18), (18, -58, 25), (18, -42, 31), (18, -24, 37))): h.lock(h.path((a0, 70 - i * 3), (a1, e1), .013, 5, .009, .011), .040, .009, tip=.4)
    for i in range(3): h.lock(h.path((24, 74 - i * 8), (66 + i * 10, 18 - i * 5), .012, 4, .008, .009), .038, .009, tip=.4)
    for i in range(7):
        a = 74 + i * 17; h.lock(h.path((a, 34 - abs(i - 2) * 4), (g[0] - 6, g[1] + r.uniform(-3, 5)), .010, 5, .006, .012), .036, .009, tip=.5); a = 286 - i * 14; h.lock(h.path((a, 34 - abs(i - 2) * 4), (g[0] + 6, g[1] + r.uniform(-3, 5)), .010, 5, .006, .012), .036, .009, tip=.5)
    b = h.at(g[0], g[1], .020); h.lock([b + Vector((-.014, 0, .004)), b, b + Vector((.014, 0, .002))], .022, .012, tip=.9, tone=-1)
    for i in range(5):
        x = r.uniform(-.010, .010); h.lock([b + Vector((x, .002, .004)), b + Vector((-.022 + x, .026, -.030)), b + Vector((-.040 + x * 1.3, .024, -.075)), b + Vector((-.046 + x, .010, -.118 - r.uniform(0, .02)))], .026, .011, tip=.1, root=.55)
    return h.object(F, rgb, col)


def wavy_short(F, rgb, col):
    """Grey waves with volume, brushed up from the forehead and out over the ears."""
    line = [(a, e - (4 if 60 < a < 300 else 0)) for a, e in HL]; h = Scalp(F); r = h.rng; h.cap(line, lambda a, t: .014 * (.35 + .65 * min(1, t * 2)), rough=.002)
    for i in range(15):
        a = 70 + 220 * i / 14; e = 4 if min(abs(a - 90), abs(a - 270)) < 26 else -26; s = 1 if a < 180 else -1; h.lock(h.path((a - s * 14, 40 + r.uniform(-6, 6)), (a + s * 6, e + r.uniform(-4, 4)), .012, 5, .010, .010), .044, .011, tip=.25, twist=.25 * s)
    for i in range(12): a = 30 * i + r.uniform(-8, 8); h.lock(h.path((a + 40, 80), (a, 40 + r.uniform(-4, 8)), .012, 4, .006, .012), .050, .011, tip=.3, twist=r.uniform(-.3, .3))
    for a0, a1, e1 in ((18, -72, 14), (20, -52, 27), (18, -30, 36), (16, -8, 41), (26, 34, 36), (28, 58, 20)): h.lock(h.path((a0, 62), (a1, e1), .014, 5, .012, .010), .046, .011, tip=.25, twist=.2)
    return h.object(F, rgb, col)


def receding(F, rgb, col):
    """A bald crown: hair only as a wreath over the ears and round the back, with a few strands on top."""
    h = Scalp(F); r = h.rng
    for row, (u, d, l, w) in enumerate(((34, 8, .006, .038), (24, -8, .010, .040), (12, -26, .009, .036))):
        for i in range(17):
            a = 60 + 240 * i / 16; near = min(abs(a - 90), abs(a - 270)) < 26; e = max(d, -2) if near else (d if 112 < a < 248 else max(d, 0)); top = u + (8 if 120 < a < 240 else 0); s = 1 if a < 180 else -1
            h.lock(h.path((a - s * 9 + r.uniform(-3, 3), max(top + r.uniform(-4, 4), e + 12)), (a + s * 8, e + r.uniform(-3, 3)), l, 4, .006, l + .006), w, .009, tip=.22, twist=.2 * s)
    for i in range(4): h.lock(h.path((40 - i * 12, 62 + i * 4), (-60 - i * 14, 50 + i * 3), .0035, 5, .004, .004), .016, .003, tip=.1)
    return h.object(F, rgb, col)


def baby(F, rgb, col, boy):
    """Thin down that follows the skull, a forelock and a curl on the crown."""
    line = [(0, 54), (22, 52), (36, 40), (46, 16), (54, -6), (64, -17), (78, -12), (92, 0), (104, -6), (114, -18), (140, -30), (180, -34), (220, -30), (246, -18), (256, -6), (268, 0), (282, -12), (296, -17), (306, -6), (314, 16), (324, 40), (338, 52), (360, 54)]; h = Scalp(F); r = h.rng; h.cap(line, .0050, rough=.0007, edge=-.0010, n=34, rows=8)
    for a0, a1, e1, w in () if F.get("plain") else ((14, -34, 45, .022), (8, -16, 36, .024), (4, 4, 41, .020), (0, 20, 47, .016)): h.lock(h.path((a0, 78), (a1, e1), .006, 5, .003, .007), w, .005, tip=.10)
    if boy:
        for a, e in ((-70, 50), (-40, 62), (60, 56), (84, 44), (30, 70)): h.lock(h.path((a * .6, e + 14), (a, e), .005, 4, .003, .010), .018, .005, tip=.10)
    c = h.at(0, 86, .003)
    for pts, w in (((0, 0, 0), (-.004, 0, .010), (.003, -.003, .020), (.013, -.004, .021)), .012), (((-.004, 0, 0), (-.012, 0, .006), (-.018, 0, .012), (-.022, 0, .011)), .010): h.lock([c + Vector(p) for p in pts], w, .005, tip=.10)
    return h.object(F, rgb, col)


FR_A = ((26, -92, 14), (26, -80, 20), (25, -66, 25), (24, -50, 28), (22, -34, 30), (20, -18, 33), (18, -2, 38))
FR_L = ((30, -96, 10), (30, -84, 14), (28, -70, 18), (26, -55, 22), (24, -40, 23), (22, -24, 25), (20, -8, 30), (30, 8, 36))


def make(F, col):
    i = F["id"]; B, R, D = (.245, .180, .150), (.480, .275, .170), (.225, .175, .155)
    if i == "F_baby": return baby(F, (.43, .29, .205), col, False)
    if i == "M_baby": return baby(F, (.40, .27, .195), col, True)
    if i == "F_child": return bob(F, R, col)
    if i == "F_teen": return gathered(F, B, col)
    if i == "F_elder": return wavy_short(F, (.60, .60, .60), col)
    if i == "M_elder": return receding(F, (.63, .635, .64), col)
    if i == "F_adult": return short_swept(F, .015, .010, FR_A, .036).object(F, D, col)
    if i == "M_adult": return short_swept(F, .016, .012, FR_A, .036).object(F, (.220, .170, .148), col)
    return tousled(F, R if i == "M_child" else (.255, .185, .152), col)
