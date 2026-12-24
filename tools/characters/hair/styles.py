"""The hairstyles: every id of the manifest with the recipe that models it. See kit.py for the pieces."""
import numpy as np

import kit
from head import direction, smoothstep, unit
from kit import braid, cap, fall_curve, flow, hang, hairline, lerp, locks, ringlet, sheet, tie, tiers, tube


def slit(phi, px):
    """Directions along a parting: phi 30 = forehead hairline, 90 = top, 120 = behind the crown; px = its offset sideways."""
    p = np.radians(phi); return unit(np.stack([np.broadcast_to(px, np.shape(phi)) * 1.0, np.sin(p), np.cos(p)], -1))


def ear_bump(d, size):
    az = np.degrees(np.arctan2(np.abs(d[..., 0]), d[..., 2])); el = np.degrees(np.arcsin(np.clip(d[..., 1], -1, 1)))
    return size * np.exp(-((az - 92) / 20) ** 2 - ((el + 22) / 22) ** 2)


def side(head, sign, U=28, part=0.0, phi=(33, 116), vol=0.020, root=0.004, front=0.0, rim=None, az0=56, ears="cover", rows=16, top=0.0, end=1.0, front_up=0.0):
    """One side of parted hair as a hull over the scalp, front (column 0) to the middle of the back (last)."""
    u = np.linspace(0, 1, U); A = slit(lerp(phi[0], phi[1], u ** 0.9), part)
    if ears == "behind":
        az = np.interp(u, [0, 0.35, 1], [113, 122, 180.0]); el = np.interp(u, [0, 0.35, 1], [-6, -16, -30.0])
        ma = np.interp(u, [0, 0.35, 1], [60, 92, 168.0]); me = np.interp(u, [0, .35, 1], [26, 34, 36.0])
        M = direction(ma * sign, me)
    else:
        az = lerp(az0, 180, u ** 0.92); el = np.interp(az, [40, 56, 75, 90, 120, 180], [18, 9, -2, -5, -14, -26.0]) if rim is None else rim(az)
        M = None
    B = direction(az * sign, el)
    if M is None:
        M = unit(A + B); M[:, 1] += 0.10 * front_up * (1 - u) ** 2; M = unit(M)

    def lift(t, d):
        h = root + (vol - root) * smoothstep(0, 0.42, t) + top * np.sin(np.pi * np.clip(t * 1.4, 0, 1)) + front * (1 - smoothstep(0, 0.35, u))[:, None] * np.sin(np.pi * np.clip(t * 1.25, 0, 1))
        return h + (ear_bump(d, 0.015) if ears == "cover" else 0)
    return flow(head, A, B, lift, rows=rows, mid=M, end=end)


def curls(mesh, head, P, count, seed=3, radius=0.0135, spacing=0.044, jitter=0.25, sides=7, lift=0.0, per=4.0):
    rng = np.random.default_rng(abs(int(seed)) + 100 * (seed < 0)); N = kit.hull_normals(P, head.C); U = len(P)
    for k in range(count):
        u = np.clip((k + 0.5 + rng.uniform(-jitter, jitter)) / count, 0, 1) * (U - 1); i = min(int(u), U - 2); f = u - i
        C = P[i] * (1 - f) + P[i + 1] * f; cut = max(5, int(len(C) * rng.uniform(0.80, 1.0))); C = C[:cut] + N[i][:cut] * (rng.uniform(-0.005, 0.005) + lift)
        ringlet(mesh, C, radius=radius * rng.uniform(0.85, 1.15), spacing=spacing * rng.uniform(0.9, 1.1), phase=rng.uniform(0, 6.28), sides=sides, shade=rng.uniform(0.88, 1.0), hull=unit(N[i].mean(0)), per=per)


def bangs(mesh, head, az=(-36, 36), root_el=54, to_el=7.5, count=9, vol=0.011, sweep=0.0, ragged=0.12, seed=5, across=4, rows=9, curve=0.0, taper=0.5, extra=0.0, centre=0.0, depth=0.004, wide=0.72, arch=3.0):
    """A fringe: from behind the hairline down over the forehead."""
    U = 22; a = np.linspace(az[0], az[1], U); s = np.linspace(-1, 1, U)
    A = direction(centre + (a - centre) * wide, root_el); B = direction(a + sweep, to_el + curve * s ** 2 - arch * (1 - s ** 2) * 0)
    M = unit(A + B); M[:, 1] += 0.10; M[:, 2] += 0.06; M = unit(M)
    P = flow(head, A, B, lambda t, d: 0.005 + vol * np.sin(np.pi * np.clip(0.12 + 0.72 * t, 0, 1)), rows=12, mid=M)
    if extra:
        P = hang(head, P, extra, rows=4, stiff=0.3, margin=0.006)
    sheet(mesh, head, P, shade=0.6, drop=0.004, cols=12, rows=6)
    locks(mesh, head, P, count, rows=rows, across=across, depth=depth, taper=taper, tip_from=0.6, ragged=ragged, seed=seed, raise_=0.002, overlap=0.22)


def parted(mesh, head, part=0.0, vol=0.020, length=0.25, back=None, front_len=None, count=13, ears="cover", wave=0.0, waves=2.2, wave_from=0.25, curl=None, curl_in=0.0, out=0.0, taper=0.8, ragged=0.12, fringe=None,
           rows=18, stiff=0.45, front=0.0, seed=1, depth=0.006, face=None, tip_from=0.6, top=0.0, across=4, layers=0, margin=0.012, u_len=None, front_up=0.0, under=True, spread=0.4, root=0.004):
    """Hair worn down from a parting."""
    cap(mesh, head)
    for sign in (1, -1):
        P = side(head, sign, part=part, vol=vol, ears=ears, front=front, top=top, front_up=front_up, root=root)
        u = np.linspace(0, 1, len(P)); L = lerp(length if front_len is None else front_len, length if back is None else back, smoothstep(0.0, 0.5, u))
        if u_len is not None:
            L = u_len(u)
        size = np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1)
        # a level cut: the free length makes up for where the strand leaves the head
        rimy = P[:, -1, 1]; L = np.maximum(L + (rimy - (head.C[1] - 0.02)), 0.004)
        H = hang(head, P, L, rows=max(4, int(L.max() / 0.022)), stiff=stiff, margin=margin, ears=ears == "cover", curl_in=curl_in, out=out)
        if under:
            sheet(mesh, head, H, cols=16, rows=12, drop=0.010 if curl else 0.007)
        if curl:
            curls(mesh, head, H, count, seed=seed + sign, **curl)
        else:
            locks(mesh, head, H, count, rows=rows, across=across, depth=depth, taper=taper, ragged=ragged, wave=wave, waves=waves, wave_from=wave_from, seed=seed + sign * 7, tip_from=tip_from, spread=spread)
            if layers:                      # shorter locks over the long ones
                for q in range(layers):
                    f = 0.45 + 0.27 * q; V = max(6, int(H.shape[1] * f)); X = H[:, :V] + kit.hull_normals(H, head.C)[:, :V] * (0.004 + 0.002 * (layers - q)) * smoothstep(0, .3, np.linspace(0, 1, V))[None, :, None]
                    if out:
                        X[:, -4:] += kit.hull_normals(H, head.C)[:, V - 4:V] * (np.linspace(0, 1, 4) ** 1.5 * 0.012)[None, :, None]
                    locks(mesh, head, X, int(count * 0.7), rows=int(rows * 0.7), across=across, depth=depth, taper=0.9, ragged=0.3, wave=wave, waves=waves, wave_from=wave_from, seed=seed + 31 + q + sign, tip_from=0.45)
    if fringe:
        bangs(mesh, head, **fringe)


def curtain(mesh, head, part=0.0, reach=0.055, count=4, vol=0.016, seed=9, out=1.0):
    """Curtain bangs: from the parting over the temples, turned out at the ends."""
    for sign in (1, -1):
        U = 10; u = np.linspace(0, 1, U); A = slit(lerp(38, 62, u), part + 0.02 * sign); B = direction(sign * lerp(38, 58, u), lerp(4, 0, u))
        M = unit(A + B); M[:, 1] += 0.05; M[:, 2] += 0.10; M = unit(M)
        P = flow(head, A, B, lambda t, d: 0.007 + vol * np.sin(np.pi * np.clip(0.1 + 0.62 * t, 0, 1)), rows=12, mid=M)
        P = hang(head, P, lerp(reach, reach + 0.02, u), rows=5, stiff=0.7, margin=0.012, out=out)
        locks(mesh, head, P, count, rows=13, across=4, depth=0.004, taper=0.8, ragged=0.15, seed=seed + sign, raise_=0.002)


def crop(mesh, head, whorl=(180, 66), count=34, top=0.018, side_=0.006, back=0.008, taper=0.75, ragged=0.10, front_to=None, messy=0.0, seed=2, depth=0.0045, rows=10, across=4, line=None, part=None, quiff=0.0, front_over=0.0, lay=0.0, fade=0.35,
         tail=0.0, across_front=0.0, n=3, layer=0.003, last=0.45):
    """Short hair combed from the whorl outwards; `quiff` lifts the front, `front_over` brings it down over the forehead."""
    kit.cap(mesh, head, line=line)
    U = 72; az = np.linspace(-180, 180, U); w0 = direction(np.array([whorl[0]]), whorl[1])[0]
    lo = (line(az) if line else hairline(az)) - front_over * smoothstep(60, 25, np.abs(az)); B = direction(az + across_front * smoothstep(70, 0, np.abs(az)), lo)
    r = unit(np.cross(w0, np.cross(B, w0))); A = unit(w0 + r * 0.10)
    M = unit(A * 0.9 + B); M = unit(M + np.array([lay, 0, 0]) * smoothstep(-.2, .5, M[:, 2:3]))

    def lift(t, d):
        el = np.degrees(np.arcsin(np.clip(d[..., 1], -1, 1))); z = d[..., 2]
        up = smoothstep(22, 58, el); h = lerp(np.where(z < -0.3, back, side_), top, up)
        a = np.abs(np.degrees(np.arctan2(d[..., 0], d[..., 2])))
        h = h + quiff * smoothstep(40, 10, a) * smoothstep(75, 38, el) * smoothstep(18, 32, el)
        return np.maximum(h * smoothstep(0, 0.12, t + 0.05) * (1 - (1 - fade) * smoothstep(0.75, 1, t) * smoothstep(60, 85, a)), 0.0018)
    P = flow(head, A, B, lift, rows=18, mid=M)
    if tail:
        P = hang(head, P, tail * smoothstep(100, 150, np.abs(az)) + 0.004, rows=6, stiff=0.6, margin=0.008)
    sheet(mesh, head, P, cols=30, rows=8, drop=0.0035, end=0.9)
    tiers(mesh, head, P, count, n=n, rows=max(5, rows - 4), across=across, depth=depth, taper=taper, last_taper=last, ragged=ragged, seed=seed, lift=layer, messy=messy, spread=0.5 + 20 * messy)


def combed_back(mesh, head, vol=0.012, count=22, to=-46, front=0.012, ears_el=(-2), seed=4, depth=0.004, wave=0.0, end=0.02, width=78, sides=True, taper=0.6, rows=16, sway=0.0):
    """Slicked back: from the front hairline over the head to the nape."""
    cap(mesh, head)
    U = 40; s = np.linspace(-1, 1, U); a = np.sign(s) * np.abs(s) ** 0.9 * width; A = direction(a, hairline(a) + 1)
    B = direction(180 - np.sign(s) * 0 - s * 62 + sway * 30, np.interp(np.abs(s), [0, 1], [to, -22])); M = direction(180 - s * 90, 90 - np.abs(s) * 62)
    M = unit(np.stack([np.sin(np.radians(s * 80)) * 1.0, np.cos(np.radians(s * 74)), np.full(U, -0.05)], -1))
    # over the top one passes through two middles
    t = np.linspace(0, 1, 26)[None, :, None]; d = unit((1 - t) ** 2 * A[:, None] + 2 * t * (1 - t) * 1.6 * M[:, None] + t ** 2 * B[:, None])
    T = t[0, :, 0][None]
    h = 0.003 + vol * smoothstep(0, 0.2, T) + front * np.exp(-((T - 0.2) / 0.13) ** 2) * (1 - np.abs(s) ** 2)[:, None]
    P = head.on(d, np.broadcast_to(h, d.shape[:2]))
    P = hang(head, P, end, rows=4, stiff=0.6, margin=0.007)
    sheet(mesh, head, P, cols=20, rows=12, drop=0.004)
    locks(mesh, head, P, count, rows=rows, across=4, depth=depth, taper=taper, ragged=0.08, wave=wave, waves=2, seed=seed, tip_from=0.75, raise_=0.0015)


def gathered(mesh, head, at, vol=0.007, count=34, region=None, depth=0.0035, seed=6, bump=0.0, line=None, close=0.10, capped=True, rows=12):
    """All hair pulled smoothly to the direction `at`. Returns the point and the outward direction there."""
    if capped:
        cap(mesh, head)
    U = 80; az = np.linspace(-180, 180, U) + 0; lo = hairline(az) if region is None else region(az); B0 = direction(az, lo); g = unit(np.asarray(at, float))
    r = unit(B0 - g * (B0 @ g)[:, None]); E = unit(g + r * close); far = np.clip(0.25 - B0 @ g, 0, 1)[:, None]; M = unit(B0 + E + far * 1.1 * np.where(B0[:, 1:2] > 0.1, [[0, 0.7, -0.5]], [[0, 0.1, -1.0]]))
    # strands from beside the ears go up and over them
    P = flow(head, B0, E, lambda t, d: 0.0015 + vol * smoothstep(0, 0.35, t) + bump * np.sin(np.pi * t), rows=16, mid=M)
    locks(mesh, head, P, count, rows=rows, across=4, depth=depth, taper=0.0, ragged=0.0, seed=seed, overlap=0.06, raise_=0.001, root=0.86, spread=0)
    top = head.on(g[None], np.array([vol + 0.002]))[0]
    return top, g


def ponytail(mesh, head, at, length=0.22, r=0.026, lobes=9, stiff=0.5, wave=0.0, seed=3, dir_=None, margin=0.035, band=True, end_out=0.0, flat=0.85, sides=36, start=0.4, pull=None):
    p, g = at; d = unit(np.asarray(g if dir_ is None else dir_, float))
    C = fall_curve(head, p, d, length, rows=18, stiff=stiff, margin=margin, end_out=end_out, pull=pull); t = np.linspace(0, 1, 18)
    if wave:
        T, S, N = kit.frames(C); C = C + S * (np.sin(t * length / 0.075 * np.pi * 2) * wave * smoothstep(0.05, 0.4, t))[:, None]
    rad = r * (start + (1 - start) * smoothstep(0, 0.28, t)) * (1 - 0.55 * smoothstep(0.55, 1, t))
    tube(mesh, C, rad, sides=sides, flat=flat, lobes=lobes, lobe=0.30, v=(0.3, 0.98), seed=seed, tip_lobes=0.030, uvs=1.0, twist=0.5)
    if band:
        tie(mesh, C[1], d, r * start * 1.0 + 0.002, thick=0.004)


def bun(mesh, head, at, r=0.030, messy=0.0, seed=2, turns=2.3, flat=0.8, band=False):
    """Hair wound around itself."""
    p, g = at; g = unit(np.asarray(g, float)); s = unit(np.cross(g, [0.2, 0.3, 1.0])); n = np.cross(g, s); rng = np.random.default_rng(abs(int(seed)) + 100 * (seed < 0))
    c = p + g * r * 0.42
    # the ball inside
    th = np.linspace(0, np.pi, 8); ph = np.linspace(0, 2 * np.pi, 17)[:-1]; q = (s[None, None] * (np.sin(th)[:, None] * np.cos(ph))[..., None] + n[None, None] * (np.sin(th)[:, None] * np.sin(ph))[..., None] + g * np.cos(th)[:, None, None] * flat)
    mesh.grid(c + q * r * 0.86, unit(q), np.zeros((*q.shape[:2], 2)) + [0, .2], np.full(q.shape[:2], 0.6), wrap=True)
    R = int(turns * 16); t = np.linspace(0, 1, R); a = t * turns * 2 * np.pi; h = lerp(-0.45, 0.80, t ** 1.1); ring = np.sqrt(np.clip(1 - h ** 2, 0.02, 1)) * 0.78
    if messy:
        ring = ring * (1 + messy * 6 * np.interp(t, np.linspace(0, 1, 12), rng.uniform(-1, 1, 12))); h = h + messy * 5 * np.interp(t, np.linspace(0, 1, 14), rng.uniform(-1, 1, 14))
    Q = c + (s * (np.cos(a) * ring)[:, None] + n * (np.sin(a) * ring)[:, None] + g * (h * flat)[:, None]) * r
    w = r * 0.40 * (1 - 0.35 * t) * np.interp(t, [0, 0.05, 0.93, 1], [0.5, 1, 1, 0.35])
    tube(mesh, Q, w, sides=12, lobes=4, lobe=0.22, v=(0.35, 0.8), uvs=1.0, hull=unit(Q - c)[:, None] * 0.5, up=g)
    if messy:
        for k in range(6):
            b = rng.uniform(0, 6.28); d = unit(s * np.cos(b) + n * np.sin(b) + g * rng.uniform(-0.2, 0.5)); o = c + d * r * 0.72; k2 = unit(np.cross(d, g) + d * 0.5)
            tube(mesh, o + (k2[None] * np.linspace(0, 1, 6)[:, None] * r * 0.62 + d[None] * (np.sin(np.linspace(0, 2.6, 6)) * r * 0.42)[:, None]), r * 0.16 * np.array([.8, 1, 1, .8, .5, .1]), sides=5, v=(.4, .9))
    if band:
        tie(mesh, p + g * 0.002, g, r * 0.62, thick=0.004)


def strays(mesh, head, spots, length=0.07, r=0.0035, seed=1, curl=0.006):
    """Loose strands at the temples."""
    rng = np.random.default_rng(abs(int(seed)) + 100 * (seed < 0))
    for az, el in spots:
        A = direction(np.array([az]), el + 6.0); B = direction(np.array([az * 1.06]), el - 14.0); P = flow(head, A, B, lambda t, d: 0.003 + 0.006 * t, rows=6)
        C = hang(head, P, length * rng.uniform(.8, 1.1), rows=8, stiff=0.3, margin=0.007)[0]; ringlet(mesh, C, radius=r, spacing=0.05, sides=5, sway=curl, lobe=.2, phase=rng.uniform(0, 6))


def scalp_points(count, lo=None, top=90, jitter=0.25, seed=1, az_max=180):
    """Even roots over the hair-bearing scalp (azimuth, elevation)."""
    rng = np.random.default_rng(abs(int(seed)) + 100 * (seed < 0)); out = []; n = int(count * 2.2)
    for i in range(n):
        y = 1 - 1.9 * (i + 0.5) / n; el = np.degrees(np.arcsin(np.clip(y, -1, 1))); az = ((i * 137.508 + rng.uniform(-9, 9) * jitter * 3) + 180) % 360 - 180
        if el > (hairline(az) + 4 if lo is None else lo(az)) and el <= top and abs(az) <= az_max:
            out.append((az, el))
    return np.array(out)


def ropes(mesh, head, roots, length, r=0.007, kind="loc", stand=0.3, fall_from=0.5, seed=4, sides=6, rows=10, part=0.0, margin=0.014, back_from=None):
    """Locs, twists or thin braids, one per root, laid outwards from the parting and hanging down."""
    rng = np.random.default_rng(abs(int(seed)) + 100 * (seed < 0))
    for az, el in roots:
        d0 = direction(np.array([az]), el)[0]; x = d0[0] - part
        sidew = np.array([np.sign(x) * (0.35 + abs(x)), -0.1, -0.25 * (d0[2] < 0.2) + 0.0]); sidew = sidew - d0 * (sidew @ d0)
        if d0[2] > 0.35:                    # from the front they fall beside the face
            sidew = np.array([np.sign(x) * (0.7 if abs(az) < 25 else 1.0), 0, -1.3 if abs(az) < 25 else -0.75]); sidew -= d0 * (sidew @ d0)
        elif d0[2] < -0.1:
            sidew = np.array([x * 1.1, -0.1, -0.6]); sidew -= d0 * (sidew @ d0)
        d1 = unit(d0 * stand + unit(sidew)); p = head.on(d0[None], np.array([0.001]))[0]; L = length * rng.uniform(0.88, 1.08) if np.isscalar(length) else length(az, el) * rng.uniform(.92, 1.06)
        L = max(L + 0.4 * (p[1] - head.C[1]), 0.02)
        P = np.stack([p - d1 * .004, p - d1 * .002, p + d0 * r * 0.4])[None]
        C = along_(hang(head, P, L, rows=max(8, int(L / 0.02)), stiff=0.7 if abs(az) < 25 and el < 70 else 0.25, margin=margin + rng.uniform(0, 0.010), shoulder=0.024 + rng.uniform(0, .008))[:, 2:], rows)
        if kind == "loc":
            t = np.linspace(0, 1, rows); tube(mesh, C, r * (1 + 0.10 * np.sin(np.arange(rows) * 2.1 + az)) * np.interp(t, [0, .1, .9, 1], [.8, 1, .95, .6]), sides=sides, v=(.35, .8), shade=rng.uniform(.86, 1), hull=d0[None, None] * 0.3, tones=0.9 + 0.1 * np.sin(np.arange(rows) * 2.1 + az))
        elif kind == "twist":
            t = np.linspace(0, 1, rows); T, S, N = kit.frames(C)
            for q in (0, np.pi):
                a = q + t * L / 0.030 * 2 * np.pi; tube(mesh, C + (S * np.cos(a)[:, None] + N * np.sin(a)[:, None]) * r * 0.5, r * 0.68 * np.interp(t, [0, .1, .85, 1], [.8, 1, 1, .4]), sides=5, v=(.35, .8), shade=rng.uniform(.86, 1), hull=d0[None, None] * 0.3, tones=0.86 + 0.14 * np.cos(a))
        else:
            t = np.linspace(0, 1, rows); w = 1 + 0.22 * np.cos(np.arange(rows) * np.pi)
            tube(mesh, C, r * w * np.interp(t, [0, .06, .94, 1], [.8, 1, 1, .5]), sides=sides, v=(.35, .8), shade=rng.uniform(.88, 1), hull=d0[None, None] * 0.3, tones=0.84 + 0.16 * (np.arange(rows) % 2), flat=.85)


def along_(P, V):
    return kit.along(P, V)[0]


def puffs(mesh, head, shape, count=130, r=0.016, seed=2, rows=5, cols=8, lo=None, sink=0.45):
    """Coils: rounded tufts all over a big soft shape (afro, short curls)."""
    rng = np.random.default_rng(abs(int(seed)) + 100 * (seed < 0)); pts = scalp_points(count, lo=lo, seed=seed)
    for az, el in pts:
        d = direction(np.array([az]), el)[0]; h = shape(az, el); q = r * rng.uniform(0.82, 1.18); c = head.on(d[None], np.array([h - sink * q]))[0]; s = unit(np.cross(d, [0.1, 1, 0.3])); n = np.cross(d, s)
        th = np.linspace(0, np.pi * 0.55, rows); ph = np.linspace(0, 2 * np.pi, cols + 1)[:-1] + rng.uniform(0, 6)
        v = s * (np.sin(th)[:, None] * np.cos(ph))[..., None] + n * (np.sin(th)[:, None] * np.sin(ph))[..., None] + d * np.cos(th)[:, None, None]
        c2 = 0.78 + 0.22 * np.cos(th * 1.1)[:, None] ** 2 + rng.uniform(-.05, .03)
        mesh.grid(c + v * q, unit(v * 0.6 + d * 1.6), np.stack(np.broadcast_arrays(ph[None] * 0.5, 0.45 + 0.1 * np.cos(th)[:, None]), -1), np.broadcast_to(c2, v.shape[:2]), wrap=True)


def spikes(mesh, head, roots, length, r=0.013, lean=None, seed=3, rows=7, sides=8, bend=0.35):
    rng = np.random.default_rng(abs(int(seed)) + 100 * (seed < 0))
    for az, el in roots:
        d = direction(np.array([az]), el)[0]; l = lean(d) if lean else np.zeros(3); a = unit(d + l + rng.uniform(-.12, .12, 3)); L = (length(az, el) if callable(length) else length) * rng.uniform(.85, 1.15); p = head.on(d[None], np.array([-0.003]))[0]
        t = np.linspace(0, 1, rows); C = p + a * (t * L)[:, None] + (l * bend + np.array([0, -0.06, 0])) * (t ** 2 * L)[:, None]
        w = np.interp(t, [0, .25, .6, 1], [1, .95, .62, .06]) * r * rng.uniform(.85, 1.15)
        tube(mesh, C, w, sides=sides, lobes=4, lobe=0.25, flat=0.75, v=(.2, .9), shade=rng.uniform(.9, 1), hull=d[None, None] * 0.5, up=unit(np.cross(d, [1, 0, 0]) + 1e-3), tones=lerp(.74, 1, smoothstep(0, .6, t)))


def buzz(mesh, head, h=0.0035, line=None, shade=0.8):
    cap(mesh, head, h=h, line=line, cols=73, rows=14, shade=shade)


# ---- the styles -------------------------------------------------------------------------------------------------
STYLES = {}


def style(*ids):
    def deco(f):
        for i in ids:
            STYLES[i] = f
        return f
    return deco


def make(name, fn, **kw):
    STYLES[name] = lambda m, h: fn(m, h, **kw)


SIDE = 0.34          # a side parting
DEEP = 0.48
FULL = dict(az=(-42, 42), count=12, to_el=7, vol=0.012, ragged=0.07, taper=0.28)

make("long_straight", parted, part=0.0, length=0.30, ears="behind", vol=0.014, ragged=0.06, taper=0.55, tip_from=0.84, count=14)
make("long_center", parted, part=0.0, length=0.30, vol=0.018, ragged=0.08, taper=0.55, tip_from=0.84, count=13)
make("long_side_part", parted, part=SIDE, length=0.30, vol=0.021, front=0.008, ragged=0.08, taper=0.6, tip_from=0.8, count=13)
make("waist_length", parted, part=0.0, length=0.47, front_len=0.36, vol=0.018, ragged=0.08, taper=0.6, tip_from=0.85, count=14, rows=22)
make("long_bangs", parted, part=0.0, length=0.29, vol=0.018, ragged=0.07, taper=0.55, tip_from=0.84, count=13, fringe=FULL)
make("long_layered", parted, part=0.12, length=0.29, vol=0.022, front_len=0.20, ragged=0.22, taper=0.72, tip_from=0.7, count=12, layers=2, out=0.35)
make("long_wavy", parted, part=0.0, length=0.27, vol=0.021, wave=0.011, waves=2.6, count=11, ragged=0.10, taper=0.75, rows=26, tip_from=0.75)
make("long_beach", parted, part=SIDE, length=0.27, vol=0.024, wave=0.009, waves=2.0, count=12, ragged=0.18, taper=0.65, tip_from=0.75, rows=24, front=0.006, seed=5)
make("long_curly", parted, part=0.10, length=0.22, vol=0.030, curl=dict(radius=0.0150, spacing=0.048), count=14)
make("shoulder_straight", parted, part=0.0, length=0.19, vol=0.018, ragged=0.05, taper=0.6, tip_from=0.85, count=13)
make("bob_long", parted, part=0.0, length=0.165, vol=0.018, ragged=0.04, taper=0.5, tip_from=0.85, count=13, curl_in=0.35, stiff=0.3)
make("bob_chin", parted, part=0.16, length=0.112, vol=0.020, ragged=0.04, taper=0.5, tip_from=0.82, count=13, curl_in=0.8, stiff=0.3)
make("bob_side", parted, part=DEEP, length=0.118, vol=0.022, front=0.010, ragged=0.05, taper=0.55, tip_from=0.82, count=13, curl_in=0.7, stiff=0.3)
make("bob_bangs", parted, part=0.0, length=0.108, vol=0.020, ragged=0.04, taper=0.5, tip_from=0.82, count=13, curl_in=0.8, stiff=0.3, fringe=FULL)
make("curly_bob", parted, part=0.14, length=0.1, vol=0.030, curl=dict(radius=0.0145, spacing=0.042), count=15)
make("wavy_medium", parted, part=0.14, length=0.175, vol=0.022, wave=0.010, waves=2.6, count=11, ragged=0.10, taper=0.6, tip_from=0.78, rows=22)
make("layered_medium", parted, part=0.14, length=0.185, front_len=0.13, vol=0.022, ragged=0.18, taper=0.72, tip_from=0.7, count=12, layers=2, out=0.45)
make("middle_part", parted, part=0.0, length=0.014, back=0.052, curl_in=0.6, vol=0.020, front=0.010, front_up=1.0, ragged=0.12, taper=0.75, count=10, rows=13, stiff=0.7, tip_from=0.6)


@style("curtain_bangs")
def _(m, h):
    parted(m, h, part=0.0, length=0.19, vol=0.018, ragged=0.07, taper=0.65, tip_from=0.8, count=13, out=0.1); curtain(m, h)


@style("shag")
def _(m, h):
    parted(m, h, part=0.0, length=0.16, vol=0.026, ragged=0.26, taper=0.78, tip_from=0.62, count=12, layers=3, out=0.55, top=0.006, seed=4)
    bangs(m, h, az=(-42, 42), to_el=5, count=11, ragged=0.35, taper=0.85, curve=-6, vol=0.013)


@style("wolf_cut")
def _(m, h):
    parted(m, h, part=0.0, length=0.09, back=0.20, vol=0.030, ragged=0.24, taper=0.78, tip_from=0.62, count=12, layers=2, out=0.6, top=0.010, seed=8)
    curtain(m, h, reach=0.03, count=4, vol=0.018); bangs(m, h, az=(-22, 22), to_el=8, count=6, ragged=0.35, taper=0.85, vol=0.012)


@style("mullet")
def _(m, h):
    crop(m, h, top=0.022, side_=0.008, back=0.014, tail=0.10, count=34, ragged=0.22, messy=0.002, front_over=9, taper=0.88, rows=13)


@style("curly_medium")
def _(m, h):
    parted(m, h, part=0.10, length=0.12, vol=0.032, curl=dict(radius=0.0155, spacing=0.045), count=14)
    parted_front_curls(m, h, 5)


def parted_front_curls(m, h, n=5, drop=8, seed=4):
    U = 10; a = np.linspace(-34, 34, U); P = flow(h, direction(a * 0.8, 62.0), direction(a * 1.05, float(drop)), lambda t, d: 0.010 + 0.016 * np.sin(np.pi * np.clip(.1 + .7 * t, 0, 1)), rows=12)
    curls(m, h, P, n, seed=seed, radius=0.0115, spacing=0.034)


@style("curly_short")
def _(m, h):
    cap(m, h, h=0.006)
    puffs(m, h, lambda az, el: 0.004 + 0.020 * smoothstep(15, 60, el), count=110, r=0.0145, rows=4, cols=7, lo=afro_line)
    pts = scalp_points(34, lo=lambda az: 34 if abs(az) < 70 else 42, seed=8); rng = np.random.default_rng(2)
    for az, el in pts:
        d = direction(np.array([az]), el)[0]; p = h.on(d[None], np.array([0.022]))[0]; s = unit(np.cross(d, unit(rng.normal(size=3)))); n = np.cross(d, s); a = np.linspace(0, 2 * np.pi * 1.25, 12)
        tube(m, p + (s * np.cos(a)[:, None] + n * np.sin(a)[:, None]) * 0.009 + d * (a / 6.28 * 0.007)[:, None], 0.0052 * np.interp(a, [0, 1, 6.5, 8], [.5, 1, 1, .4]), sides=5, v=(.4, .8), hull=d[None, None] * .5, shade=rng.uniform(.88, 1))


def afro_line(az):
    return max(float(hairline(az)) + 3, -24.0 if abs(az) < 112 else -44.0) if abs(az) < 62 or abs(az) > 100 else 2.0


@style("afro")
def _(m, h):
    f = lambda el, az: 0.054 * smoothstep(-6, 34, el - np.minimum(hairline(az), 8 + 0 * el) * 1.0 - 12 * (np.abs(az) < 50)) + 0.002
    cap(m, h, h=0.004, cols=49, rows=12, bump=f, shade=0.84); puffs(m, h, lambda az, el: 0.004 + f(np.array(el), az) * 0.98, count=230, r=0.0215, rows=4, cols=8, lo=afro_line, sink=.6)


@style("afro_short")
def _(m, h):
    f = lambda el, az: 0.021 * smoothstep(-4, 26, el - hairline(az)) + 0.001
    cap(m, h, h=0.003, cols=49, rows=12, bump=f, shade=0.84); puffs(m, h, lambda az, el: 0.001 + f(np.array(el), az), count=200, r=0.0160, rows=4, cols=7, lo=afro_line, sink=.6)


make("short_crop", crop, count=34, top=0.015, side_=0.005, back=0.007, front_over=4, quiff=0.004, ragged=0.12)
make("crew_cut", crop, count=40, top=0.010, side_=0.0028, back=0.0035, ragged=0.10, depth=0.003, quiff=0.006, taper=0.6)
make("caesar", crop, count=36, top=0.012, side_=0.0045, back=0.006, front_over=12, ragged=0.05, taper=0.45, whorl=(180, 58))
make("short_textured", crop, count=40, top=0.020, side_=0.0045, back=0.006, front_over=9, ragged=0.30, messy=0.006, taper=0.9, seed=7)
make("pixie", crop, count=34, top=0.021, side_=0.011, back=0.011, front_over=15, across_front=16, ragged=0.20, messy=0.0015, taper=0.85, whorl=(160, 60), lay=0.25, tail=0.012)
make("slick_back", combed_back)


def short_part(m, h, part=0.36, top=0.020, over=0.014, count=9, length=0.004, side_=0.006, lineup=0, wide=1.0, seed=3, messy=0.0):
    """A side parting on short hair: a full top combed over, close sides."""
    cap(m, h); crop_sides(m, h, side_)
    U = 26; u = np.linspace(0, 1, U); A = slit(lerp(31, 122, u), part)
    az = lerp(-26, -166, u); B = direction(az, np.interp(-az, [26, 60, 110, 166], [36, 26, 26, 30.0])); M = unit(A + B); M[:, 1] += 0.35; M[:, 2] += 0.12 * (1 - u); M = unit(M)
    P = flow(h, A, B, lambda t, d: 0.004 + top * (1 - 0.65 * smoothstep(.62, 1, u))[:, None] * np.sin(np.pi * np.clip(0.06 + 0.80 * t, 0, 1)) + over * (1 - smoothstep(0, .4, u))[:, None] * np.sin(np.pi * np.clip(t * 1.05, 0, 1)), rows=16, mid=M)
    sheet(m, h, P, cols=14, rows=9); locks(m, h, P, count, rows=13, across=5, depth=0.0045, taper=0.6, ragged=0.10, seed=seed, tip_from=0.7, raise_=0.002 + messy)
    A2 = slit(lerp(31, 122, u), part); az = lerp(48, 170, u); B2 = direction(az, np.interp(az, [48, 60, 110, 170], [20, 12, 8, 14.0])); P = flow(h, A2, B2, lambda t, d: 0.003 + 0.008 * np.sin(np.pi * np.clip(.1 + .8 * t, 0, 1)), rows=10)
    locks(m, h, P, count, rows=8, across=4, depth=0.003, taper=0.6, ragged=0.10, seed=seed + 1)


def crop_sides(m, h, thick=0.006, count=26, top_el=34, seed=3):
    """Close-cut sides and back below the top."""
    U = 60; az = np.linspace(38, 322, U); B = direction(az, hairline(az)); A = direction(az, np.maximum(top_el, hairline(az) + 14.0))
    P = flow(h, A, B, lambda t, d: 0.0012 + thick * (1 - 0.8 * smoothstep(0.3, 1, t)), rows=9); locks(m, h, P, count, rows=6, across=3, depth=0.0022, taper=0.35, ragged=0.06, seed=seed, raise_=0.0005)


make("side_part_short", short_part, top=0.018, over=0.010)
make("ivy_league", short_part, part=0.30, top=0.014, over=0.008, side_=0.004, count=9, seed=6)


@style("undercut")
def _(m, h):
    short_part(m, h, part=0.44, top=0.027, over=0.020, side_=0.0015, count=8, seed=9)


@style("side_swept")
def _(m, h):
    crop(m, h, count=30, top=0.018, side_=0.008, back=0.010, ragged=0.12, tail=0.01)
    U = 16; u = np.linspace(0, 1, U); A = slit(lerp(40, 84, u), 0.42); B = direction(lerp(-30, -62, u), lerp(4, 4, u)); M = unit(A + B); M[:, 2] += 0.25; M[:, 1] += 0.15; M = unit(M)
    P = flow(h, A, B, lambda t, d: 0.010 + 0.020 * np.sin(np.pi * np.clip(.08 + .7 * t, 0, 1)), rows=14, mid=M); P = hang(h, P, lerp(.004, .016, u), rows=3, stiff=.6, margin=.007)
    sheet(m, h, P, cols=10, rows=8); locks(m, h, P, 7, rows=13, across=5, depth=.005, taper=.85, ragged=.18, seed=4)


@style("receding")
def _(m, h):
    line = lambda az: hairline(az) + 20 * smoothstep(62, 34, np.abs(((np.asarray(az, float) + 180) % 360) - 180)) - 7 * smoothstep(14, 0, np.abs(((np.asarray(az, float) + 180) % 360) - 180))
    crop(m, h, count=34, top=0.008, side_=0.005, back=0.006, ragged=0.10, line=line, depth=0.003)


@style("buzz_cut")
def _(m, h):
    buzz(m, h)


@style("faux_hawk")
def _(m, h):
    cap(m, h); crop_sides(m, h, 0.005, top_el=40)
    for s in (1, -1):
        U = 26; u = np.linspace(0, 1, U); A = direction(s * lerp(20, 172, u), np.interp(u, [0, .2, .8, 1], [33, 34, 34, 20.0])); B = slit(lerp(26, 150, u), -.03 * s)
        P = flow(h, A, B, lambda t, d: .003 + (.030 * (1 - .55 * smoothstep(.55, 1, u)))[:, None] * t ** 1.7, rows=12)
        sheet(m, h, P, cols=12, rows=7); locks(m, h, P, 13, rows=10, across=4, depth=.0045, taper=.8, tip_from=.6, ragged=.10, seed=5 + s, raise_=.003, spread=1.2)


@style("mohawk")
def _(m, h):
    buzz(m, h, h=0.0016, shade=0.62); ridge(m, h, 0.072, 0.085, 0.17)


def ridge(m, h, tall, r, wide):
    rng = np.random.default_rng(4)
    for phi in np.linspace(33, 200, 17 if tall > .05 else 14):
        for x in (-wide * .5, wide * .5) if tall < .05 else (-wide * .32, wide * .32):
            p = np.radians(phi); d = unit(np.array([x, np.sin(p), np.cos(p)])); o = h.on(d[None], np.array([-0.002]))[0]; L = tall * (0.72 + 0.28 * np.sin(np.radians(np.clip((phi - 20) * 1.05, 0, 180)))) * rng.uniform(.9, 1.1)
            a = unit(d + np.array([-x * (1.5 if tall < .05 else 1.0), 0.15, 0.10 if phi < 70 else 0])); t = np.linspace(0, 1, 7); C = o + a * (t * L)[:, None] + np.array([0, 0, -0.30]) * (t ** 2 * L)[:, None]
            tube(m, C, 0.0155 * np.interp(t, [0, .4, .8, 1], [1, .95, .6, .08]), sides=10, lobes=4, lobe=.28, flat=.72, v=(.15, .95), up=np.array([1.0, 0, 0.01]), hull=unit(np.array([x, .2, 0]))[None, None] * .4, tones=lerp(.74, 1, t), twist=.2)


@style("spiky")
def _(m, h):
    cap(m, h, h=.004); crop_sides(m, h, 0.007, top_el=38)
    spikes(m, h, scalp_points(46, lo=lambda az: 33 if abs(az) < 60 else 24, seed=3), lambda az, el: 0.030 + 0.020 * smoothstep(20, 70, el), r=0.0155, lean=lambda d: np.array([d[0] * .25, 0.25, 0.30 * (d[2] > .2)]))


# gathered
BACK = direction(180, 8.0); HIGH = direction(180, 52.0); LOW = direction(180, -26.0); CROWN = direction(180, 80.0)


def pony(m, h, at, length, dir_, **kw):
    a = gathered(m, h, at, vol=kw.pop("vol", .008), bump=kw.pop("bump", 0.0)); ponytail(m, h, a, length, dir_=dir_, **kw)


make("ponytail_mid", pony, at=BACK, length=0.24, dir_=(0, .25, -1), r=.030)
make("ponytail_high", pony, at=HIGH, length=0.30, dir_=(0, .75, -.75), r=.031, stiff=.62)
make("ponytail_low", pony, at=LOW, length=0.22, dir_=(0, -.4, -1), r=.027, stiff=.2)


@style("ponytail_side")
def _(m, h):
    a = gathered(m, h, direction(148, -14.0), vol=.011, bump=.003); ponytail(m, h, a, .24, dir_=(.9, -.2, -.35), r=.027, stiff=.3, pull=np.array([.25, 0, .9])); bangs(m, h, az=(-34, 34), sweep=10, count=8, taper=.6, ragged=.15)


@style("pigtails")
def _(m, h):
    for s in (1, -1):
        half(m, h, s, direction(s * 112, 4.0), capped=s > 0, count=17); p = h.on(direction(np.array([s * 112]), 4.0), np.array([.010]))[0]
        ponytail(m, h, (p, None), .17, dir_=(s * 1, .15, -.2), r=.026, stiff=.35, seed=3 + s, margin=.03)
    bangs(m, h, **FULL)


def half(m, h, s, at, vol=.008, count=18, capped=True, seed=6, front=33):
    """One half of the head, from the middle parting, gathered at `at`."""
    if capped:
        cap(m, h)
    U = 46; g = unit(np.asarray(at, float)); q = np.linspace(0, 1, U)
    # around the half: down the parting from front to nape, then along the hairline back to the front
    phi = np.linspace(front, 228, 24); mid = unit(np.stack([np.full(24, .015 * s), np.sin(np.radians(phi)), np.cos(np.radians(phi))], -1)); az = np.linspace(178, 2, 24); edge = direction(az * s, hairline(az))
    B0 = np.concatenate([mid, edge]); r = unit(B0 - g * (B0 @ g)[:, None]); E = unit(g + r * .10)
    P = flow(h, B0, E, lambda t, d: .0018 + vol * smoothstep(0, .3, t), rows=14); locks(m, h, P, count, rows=10, across=4, depth=.0032, taper=0, ragged=0, seed=seed, overlap=.05, raise_=.001, root=.8, spread=0)


@style("space_buns")
def _(m, h):
    for s in (1, -1):
        at = direction(s * 105, 52.0); half(m, h, s, at, capped=s > 0); p = h.on(at[None], np.array([.006]))[0]; bun(m, h, (p, unit(at + np.array([0, .25, 0]))), r=.034, seed=s + 3)
    bangs(m, h, **FULL)


@style("top_bun")
def _(m, h):
    a = gathered(m, h, CROWN); bun(m, h, a, r=.038, band=True)


@style("messy_bun")
def _(m, h):
    a = gathered(m, h, CROWN, vol=.012, bump=.004); bun(m, h, a, r=.040, messy=.02, turns=2.8); strays(m, h, [(52, 14), (-52, 14), (44, 22)], length=.06)


@style("low_bun")
def _(m, h):
    a = gathered(m, h, direction(180, -24.0)); bun(m, h, a, r=.034)


@style("top_knot")
def _(m, h):
    cap(m, h, shade=.62); a = gathered(m, h, direction(180, 72.0), region=lambda az: np.where(np.abs(az) < 60, hairline(az), np.interp(np.abs(az), [60, 90, 180], [12, 22, 16.0])), capped=False, count=28); bun(m, h, a, r=.026, turns=2, band=True)


@style("half_up")
def _(m, h):
    parted(m, h, part=0.0, length=.24, ears="behind", vol=.014, ragged=.08, taper=.55, tip_from=.82, count=13, wave=.004)
    a = gathered(m, h, direction(180, 26.0), vol=.016, region=lambda az: np.where(np.abs(az) < 60, hairline(az), np.interp(np.abs(az), [60, 90, 180], [6, 12, 4.0])), capped=False, count=26); ponytail(m, h, a, .15, dir_=(0, -.1, -1), r=.022, stiff=.15, margin=.034)


@style("braid_single")
def _(m, h):
    p, g = gathered(m, h, LOW); C = fall_curve(h, p, unit(np.array([0, -.5, -1])), .28, rows=26, stiff=.15, margin=.036); braid(m, C, [.020, .024, .021, .013], turns=5.5)


@style("braided_ponytail")
def _(m, h):
    p, g = gathered(m, h, HIGH); C = fall_curve(h, p, unit(np.array([0, .7, -.8])), .33, rows=28, stiff=.55, margin=.036); tie(m, C[1], C[2] - C[0], .017, thick=.004); braid(m, C[1:], [.017, .024, .021, .013], turns=6)


@style("braids_two")
def _(m, h):
    for s in (1, -1):
        at = direction(s * 116, -22.0); half(m, h, s, at, capped=s > 0); p = h.on(at[None], np.array([.008]))[0]
        C = fall_curve(h, p, unit(np.array([s * .7, -1, .15])), .25, rows=24, stiff=.12, margin=.030, pull=np.array([s * .05, 0, .55])); braid(m, C, [.017, .020, .018, .011], turns=5.5)


@style("box_braids")
def _(m, h):
    cap(m, h, shade=.72, h=.004); ropes(m, h, scalp_points(74, seed=5, jitter=.1), .28, r=.0066, kind="braid", rows=14, sides=5, stand=.35)


@style("locs_long")
def _(m, h):
    cap(m, h, shade=.72, h=.004); ropes(m, h, scalp_points(66, seed=6, jitter=.15), .24, r=.0084, kind="loc", rows=12, sides=6, stand=.4)


@style("dreads_short")
def _(m, h):
    cap(m, h, shade=.72, h=.004); ropes(m, h, scalp_points(78, seed=7), .072, r=.0078, kind="loc", rows=9, sides=6, stand=.9, margin=.010)


@style("twists_short")
def _(m, h):
    cap(m, h, shade=.72, h=.004); ropes(m, h, scalp_points(64, seed=9), .045, r=.0085, kind="twist", rows=8, stand=1.3, margin=.008)


@style("cornrows")
def _(m, h):
    cap(m, h, h=.0012, shade=.55)
    for x in np.linspace(-1, 1, 11):
        a = np.sign(x) * abs(x) ** .9 * 74; t = np.linspace(0, 1, 40)[:, None]; A = direction(a, float(hairline(a)) + 1); B = direction(180 - x * 40, -44.0); M = unit(np.array([np.sin(np.radians(x * 76)), np.cos(np.radians(x * 70)), -.05]))
        d = unit((1 - t) ** 2 * A + 2 * t * (1 - t) * 1.6 * M + t ** 2 * B); C = h.on(d, np.full(40, .0045))
        L = np.concatenate([C, fall_curve(h, C[-1], unit(C[-1] - C[-3]), .075, rows=8, stiff=.2, margin=.014)[1:]]); w = 1 + .20 * np.cos(np.arange(len(L)) * np.pi)
        tube(m, L, .0072 * w * np.interp(np.linspace(0, 1, len(L)), [0, .05, .9, 1], [.5, 1, .9, .4]), sides=6, v=(.4, .7), tones=.78 + .22 * (np.arange(len(L)) % 2), hull=unit(np.concatenate([d, np.repeat(d[-1:], 7, 0)]))[:, None] * .4, flat=.8)
