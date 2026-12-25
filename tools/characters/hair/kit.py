"""The pieces a hairstyle is modelled from. All of them write into a `Mesh`.

A head of hair is a hull (a smooth surface of strands: `flow` over the scalp, `hang` below it) cut into `locks`: broad, softly
rounded strips that lie edge to edge at the root, overlap a little further down and part at the tips. Their normals lean on the
hull's, so the hair shades as one volume with locks in it and not as loose shards. Tubes make braids, twists, ringlets and
tails; `cap` paints the scalp under everything, so no skin shows between locks.
"""
import numpy as np

from head import direction, smoothstep, unit

# the hairline: elevation per azimuth (degrees), mirrored left and right
HAIRLINE = np.array([(0, 31), (18, 31), (34, 27), (46, 19), (55, 7), (62, -8), (70, -18), (78, -12), (88, -4), (100, -5), (110, -14), (120, -32),
                     (135, -45), (155, -50), (180, -50)], float)


def hairline(az, raise_front=0.0, line=HAIRLINE):
    a = np.abs((np.asarray(az, float) + 180) % 360 - 180)
    return np.interp(a, line[:, 0], line[:, 1]) + raise_front * smoothstep(75, 30, a)


class Mesh:
    def __init__(self):
        self.p, self.n, self.uv, self.c, self.f, self.count = [], [], [], [], [], 0

    def add(self, p, n, uv, c, f):
        p = np.asarray(p, float).reshape(-1, 3)
        self.p.append(p); self.n.append(unit(np.asarray(n, float).reshape(-1, 3))); self.uv.append(np.asarray(uv, float).reshape(-1, 2))
        self.c.append(np.clip(np.asarray(c, float).reshape(-1), 0, 1)); self.f.append(np.asarray(f, int).reshape(-1, 3) + self.count); self.count += len(p)

    def grid(self, P, N, UV, C, wrap=False):
        """A rows x columns surface; `wrap` closes it around the columns."""
        r, c = P.shape[:2]; i = np.arange(r * c).reshape(r, c)
        if wrap:
            i = np.concatenate([i, i[:, :1]], 1)
        a, b, d, e = i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]
        F = np.concatenate([np.stack([a, b, d], -1).reshape(-1, 3), np.stack([a, d, e], -1).reshape(-1, 3)])
        # the winding follows the normals
        Q = P.reshape(-1, 3); g = np.cross(Q[F[:, 1]] - Q[F[:, 0]], Q[F[:, 2]] - Q[F[:, 0]]); nn = N.reshape(-1, 3)[F].sum(1)
        area = np.linalg.norm(g, axis=1); flip = (g * nn).sum(1) < 0
        F[flip] = F[flip][:, ::-1]
        self.add(P, N, UV, C, F[area > 1e-10])

    def done(self):
        return tuple(np.concatenate(x) for x in (self.p, self.n, self.uv, self.c, self.f))


def lerp(a, b, t):
    return a + (b - a) * t


def along(P, V):
    """Resamples polylines (columns, rows, 3) to V rows evenly spaced by length."""
    s = np.concatenate([np.zeros((len(P), 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), 1)], 1)
    out = np.empty((len(P), V, 3))
    for i in range(len(P)):
        t = np.linspace(0, s[i, -1], V)
        for k in range(3):
            out[i, :, k] = np.interp(t, s[i], P[i, :, k])
    return out


def smooth(P, times, axis, wrap=False):
    for _ in range(times):
        if wrap:
            P = 0.5 * P + 0.25 * (np.roll(P, 1, axis) + np.roll(P, -1, axis))
        else:
            Q = np.moveaxis(P, axis, 0).copy(); Q[1:-1] = 0.5 * Q[1:-1] + 0.25 * (Q[:-2] + Q[2:]); P = np.moveaxis(Q, 0, axis)
    return P


def flow(head, A, B, lift, rows=14, mid=None, end=1.0):
    """Strands over the scalp from directions A to B (columns, 3), `lift(t, d)` metres above it. Returns (columns, rows, 3)."""
    M = unit(A + B) if mid is None else mid
    t = np.linspace(0, end, rows)[None, :, None]
    d = unit((1 - t) ** 2 * A[:, None] + 2 * t * (1 - t) * M[:, None] + t ** 2 * B[:, None])
    return head.on(d, lift(np.broadcast_to(t[..., 0], d.shape[:2]), d))


def hang(head, P, length, rows=14, stiff=0.5, margin=0.012, ears=False, curl_in=0.0, out=0.0, pull=None, shoulder=0.022):
    """Lets strands go on past the scalp for `length` (per column): they keep their direction for a while (`stiff`), then
    fall, and rest on neck, shoulders and back. `curl_in` / `out` bend the ends towards or away from the neck."""
    U = len(P); L = np.broadcast_to(length, U).astype(float); p = P[:, -1].copy(); d = unit(P[:, -1] - P[:, -3]); ds = (L / rows)[:, None]
    axis = np.array([0, 0, head.C[2] - 0.012]); res = [P]
    down = np.array([0, -1.0, 0]); new = []
    for k in range(rows):
        t = (k + 1) / rows
        fall = 1 - np.exp(-(k + 1) * ds / (0.03 + 0.10 * stiff))
        away = (p - axis) * [1, 0, 1]; away = unit(away)
        g = down + away * (out * t ** 2 * 1.6 - curl_in * smoothstep(0.45, 1, t) * 1.3)
        if pull is not None:
            g = g + pull * t
        d = unit(d * (1 - fall) + unit(g) * fall)
        p = p + d * ds
        m = np.where(p[:, 1] < head.C[1] - 0.13, shoulder, margin)
        q = head.outside(p, m); p = q
        new.append(p)
    H = np.stack(new, 1); H = smooth(H, 2, 0)
    Q = np.concatenate([P, H], 1)
    return smooth(Q, 1, 1)


def hull_normals(P, C):
    du = np.gradient(P, axis=0); dv = np.gradient(P, axis=1); n = np.cross(du, dv); n = unit(n)
    ref = P - np.array([C[0], 0, C[2]]) * [1, 0, 1]; ref = ref - np.array([0, C[1], 0]) * 1.0
    ref[..., 1] = np.maximum(ref[..., 1], 0)
    s = np.sign((n * ref).sum(-1, keepdims=True)); s[s == 0] = 1
    n = n * s; bad = (np.linalg.norm(np.cross(du, dv), axis=-1) < 1e-10)
    n[bad] = unit(ref[bad])
    return unit(smooth(smooth(n, 1, 0), 1, 1))


def locks(mesh, head, P, count, rows=16, across=4, depth=0.005, overlap=0.10, taper=0.82, tip_from=0.55, ragged=0.10, raise_=0.003,
          wave=0.0, waves=2.0, wave_from=0.25, seed=1, shade=1.0, root=0.72, round_=0.5, spread=0.0, v0=0.0, edge_low=(False, False)):
    """Cuts a hull (columns, rows, 3) into `count` locks."""
    rng = np.random.default_rng(abs(int(seed)) + 100 * (seed < 0)); N = hull_normals(P, head.C); U = len(P)
    H = along(P, 40); HN = np.stack([np.stack([np.interp(np.linspace(0, 1, 40), np.linspace(0, 1, P.shape[1]), N[i, :, k]) for k in range(3)], -1) for i in range(U)]); HN = unit(HN)
    size = np.linalg.norm(np.diff(H, axis=1), axis=2).sum(1)
    w = 1 + 0.35 * rng.uniform(-1, 1, count); edges = np.concatenate([[0], np.cumsum(w) / w.sum()])
    for k in range(count):
        a, b = edges[k], edges[k + 1]; mid = (a + b) / 2; half = (b - a) / 2
        tmax = 1 - ragged * rng.random(); t = np.concatenate([np.linspace(0, 0.9, rows - 2), [0.965, 1.0]]) * tmax
        s = np.linspace(-1, 1, across + 1)
        tt = t / tmax
        width = (1 + overlap * smoothstep(0.05, 0.35, tt)) * (1 - taper * smoothstep(tip_from, 1.0, tt) ** 1.6) * np.where(tt > 0.88, np.sqrt(np.clip(1 - ((tt - 0.88) / 0.123) ** 2, 0.02, 1)), 1)
        uu = np.clip(mid + s[None] * half * width[:, None] + spread * half * tt[:, None] ** 2 * rng.uniform(-1, 1), 0, 1) * (U - 1)
        vv = np.broadcast_to(t[:, None], uu.shape) * 39

        def pick(X):
            i = np.minimum(uu.astype(int), U - 2); fu = (uu - i)[..., None]; j = np.minimum(vv.astype(int), 38); fv = (vv - j)[..., None]
            return (X[i, j] * (1 - fu) + X[i + 1, j] * fu) * (1 - fv) + (X[i, j + 1] * (1 - fu) + X[i + 1, j + 1] * fu) * fv
        Q, n = pick(H), unit(pick(HN))
        L = size[int(mid * (U - 1))]
        up = rng.uniform(-0.4, 1) * raise_ * smoothstep(0.0, 0.3, tt)
        prof = (1 - np.abs(s) ** 2.2)[None] * 1.0
        thin = smoothstep(0, 0.12, tt) * (1 - 0.75 * smoothstep(0.7, 1, tt))
        Q = Q + n * (up[:, None] - depth * (1 - prof) * thin[:, None])[..., None]
        side = unit(Q[:, -1] - Q[:, 0])[:, None]
        if wave:
            ph = waves * 2 * np.pi * tt * (L / 0.3) + rng.uniform(-0.5, 0.5) + k * 0.35; amp = wave * smoothstep(wave_from, wave_from + 0.3, tt)
            Q = Q + side * (np.sin(ph) * amp)[:, None, None] + n * (np.cos(ph) * amp * 0.55)[:, None, None]
        # own rounded normal over the hull's
        nn = unit(n + side * (s[None, :, None] * round_))
        if wave:
            nn = unit(nn + unit(np.gradient(Q, axis=0)) * (np.sin(ph) * smoothstep(wave_from, wave_from + .3, tt) * 0.45)[:, None, None])
        tone = rng.uniform(-0.05, 0.05)
        c = shade * (lerp(root, 1.0, smoothstep(0.0, 0.3, tt))[:, None] * (0.80 + 0.20 * prof) + tone)
        uvu = k * 0.61 + s[None] * 0.42 * np.maximum(width, .35)[:, None]
        uv = np.stack([np.broadcast_to(uvu, c.shape), np.broadcast_to(v0 + (1 - v0) * t[:, None], c.shape)], -1)
        mesh.grid(Q, nn, uv, c)


def sheet(mesh, head, P, shade=0.70, drop=0.006, cols=None, rows=None, end=0.93):
    """A plain dark layer just under the locks: what one sees between them."""
    P = P[:, :max(4, int(round(P.shape[1] * end)))]; N = hull_normals(P, head.C); Q = P - N * drop
    iu = np.linspace(0, len(P) - 1, cols or min(len(P), 22)).round().astype(int); iv = np.linspace(0, P.shape[1] - 1, rows or min(P.shape[1], 14)).round().astype(int)
    Q, N = Q[np.ix_(iu, iv)], N[np.ix_(iu, iv)]
    uv = np.stack(np.meshgrid(np.linspace(0, 3, len(iu)), np.linspace(0, 0.3, len(iv)), indexing="ij"), -1)
    mesh.grid(Q, N, uv, np.full(Q.shape[:2], shade))


def cap(mesh, head, h=0.0022, line=None, shade=0.86, az=(-180, 180), cols=49, rows=9, bump=None, top=90, soft=0.0014):
    """The scalp painted in the hair's colour, inside the hairline."""
    a = np.linspace(az[0], az[1], cols); lo = line(a) if line else hairline(a)
    t = np.linspace(0, 1, rows) ** 0.8
    el = lo[None] + (top - lo[None]) * t[:, None]; d = direction(np.broadcast_to(a, el.shape), el)
    lift = h * smoothstep(0, 0.16, t)[:, None] + soft * (t[:, None] > 0) - 0.0012 * (t[:, None] == 0)
    if bump is not None:
        lift = lift + bump(el, np.broadcast_to(a, el.shape)) * smoothstep(0, 0.2, t)[:, None]
    P = head.on(d, np.broadcast_to(lift, el.shape))
    N = smooth(unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))), 1, 0); N = np.where((N * d).sum(-1, keepdims=True) < 0, -N, N); N[-1] = d[-1]
    uv = np.stack([np.broadcast_to(a / 40, el.shape), np.broadcast_to(0.15 + 0.2 * t[:, None], el.shape)], -1)
    mesh.grid(P, N, uv, np.full(el.shape, shade) * (0.93 + 0.07 * smoothstep(0, 0.3, t))[:, None])


def frames(P, up=np.array([0, 0, 1.0])):
    """Tangent, side and normal along a curve, without twist."""
    T = unit(np.gradient(P, axis=0)); n = up - T[0] * (up @ T[0]); n = n / max(np.linalg.norm(n), 1e-6) if np.linalg.norm(n) > 1e-3 else unit(np.cross(T[0], [1.0, 0.2, 0.1]))
    Ns = [n]
    for k in range(1, len(P)):
        n = Ns[-1] - T[k] * (Ns[-1] @ T[k]); Ns.append(n / max(np.linalg.norm(n), 1e-9))
    N = np.stack(Ns)
    return T, np.cross(T, N), N


def tube(mesh, P, radius, sides=6, flat=1.0, lobes=0, lobe=0.0, shade=1.0, uvs=1.0, v=(0.2, 0.9), up=np.array([0, 0, 1.0]), closed_tip=True, seed=0, tip_lobes=0.0, twist=0.0,
         hull=None, tones=None):
    """A round lock along a curve. `lobes` cuts grooves lengthwise (a tail of many locks)."""
    P = np.asarray(P, float); R = len(P); r = np.broadcast_to(radius, R).astype(float); T, S, N = frames(P, up)
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)[None] + twist * np.linspace(0, 1, R)[:, None]
    base = np.linspace(0, 2 * np.pi, sides, endpoint=False); g = np.abs(np.cos(base * lobes / 2)) ** 0.7 if lobes else np.ones(sides)
    rr = r[:, None] * (1 - lobe * (1 - g))[None]
    Q = P[:, None] + S[:, None] * (np.cos(a) * rr)[..., None] + N[:, None] * (np.sin(a) * rr * flat)[..., None]
    if tip_lobes and lobes:
        rng = np.random.default_rng(abs(int(seed)) + 100 * (seed < 0)); idx = np.floor((base * lobes / (2 * np.pi)) + 0.5).astype(int) % lobes; cut = rng.random(lobes)[idx]
        Q = Q - T[:, None] * (tip_lobes * smoothstep(0.55, 1, np.linspace(0, 1, R))[:, None] * (cut + 1.2 * (1 - g))[None])[..., None]
    n = unit(S[:, None] * np.cos(a)[..., None] + N[:, None] * (np.sin(a) / max(flat, .2))[..., None])
    if lobes:                                                  # the grooves' own slope
        dg = np.gradient(np.concatenate([g[-1:], g, g[:1]]))[1:-1] * sides / (2 * np.pi)
        tang = -S[:, None] * np.sin(a)[..., None] + N[:, None] * np.cos(a)[..., None]
        n = unit(n - tang * (lobe * dg * 0.9)[None, :, None])
    if hull is not None:
        n = unit(n + hull)
    c = shade * (0.72 + 0.28 * g)[None] * np.ones((R, 1))
    if tones is not None:
        c = c * np.asarray(tones)[:, None]
    uv = np.stack([np.broadcast_to(base / (2 * np.pi) * uvs * (lobes or 1), c.shape), np.broadcast_to(np.linspace(v[0], v[1], R)[:, None], c.shape)], -1)
    mesh.grid(Q, n, uv, c, wrap=True)
    for at, sign in ((0, -1), (-1, 1)) if closed_tip else ():
        i = np.arange(sides); m = np.concatenate([Q[at], [Q[at].mean(0) + sign * T[at] * r[at] * 0.35]])
        f = np.stack([i, (i + 1) % sides, np.full(sides, sides)], -1)
        f = f[:, ::-1] if sign < 0 else f
        mesh.add(m, np.concatenate([unit(n[at] + sign * T[at] * 0.6), [sign * T[at]]]), np.concatenate([uv[at], [[0, v[0] if sign < 0 else v[1]]]]), np.concatenate([c[at], [c[at].mean()]]), f)


def tie(mesh, at, axis, r, thick=0.0035, shade=0.22):
    """The band around a tail."""
    axis = unit(np.asarray(axis, float)); s = unit(np.cross(axis, [0.3, 1, 0.2])); n = np.cross(axis, s); a = np.linspace(0, 2 * np.pi, 13)
    ring = at + s * np.cos(a)[:, None] * r + n * np.sin(a)[:, None] * r
    T = -s * np.sin(a)[:, None] + n * np.cos(a)[:, None]; b = np.linspace(0, 2 * np.pi, 6)[:-1]; o = unit(ring - at)
    Q = ring[:, None] + o[:, None] * (np.cos(b) * thick)[None, :, None] + axis * (np.sin(b) * thick * 1.7)[None, :, None]
    mesh.grid(Q, unit(Q - ring[:, None]), np.zeros((*Q.shape[:2], 2)) + [0, 0.2], np.full(Q.shape[:2], shade), wrap=True)


def fall_curve(head, p, d, length, rows=20, stiff=0.5, margin=0.03, end_out=0.0, pull=None):
    """One curve (a tail's middle, a loc) from p in direction d that falls and rests on the body."""
    P = np.stack([p - d * 0.004, p - d * 0.002, p])[None]
    return along(hang(head, P, length, rows=rows, stiff=stiff, margin=margin, shoulder=margin + 0.008, out=end_out, pull=pull)[:, 2:], rows)[0]


def braid(mesh, P, radius, turns=9.0, sides=6, shade=1.0, tuft=0.05, flat=0.8, rows=None, up=np.array([0, 0, 1.0]), band=True):
    """Three strands plaited around a curve."""
    rows = rows or int(turns * 7); C = along(P[None], rows)[0]; T, S, N = frames(C, up); t = np.linspace(0, 1, rows); r = np.interp(t, np.linspace(0, 1, len(np.atleast_1d(radius))), np.atleast_1d(radius))
    for k in range(3):
        a = 2 * np.pi * (turns * t / 1.0 + k / 3)
        Q = C + S * (np.sin(a) * r * 0.62)[:, None] + N * (np.sin(2 * a) * r * 0.36)[:, None]
        hull = unit(Q - C + 1e-6)[:, None] * 0.55
        tube(mesh, Q, r * 0.60, sides=sides, flat=flat, shade=shade, v=(0.35, 0.75), up=up, hull=hull, tones=0.84 + 0.16 * np.clip(np.sin(2 * a) + 0.5, 0, 1), uvs=1.2)
    if tuft:
        e = C[-1]; d = T[-1]
        if band:
            tie(mesh, e, d, r[-1] * 0.72, thick=0.0028)
        Q = e + d * (np.linspace(0, 1, 6) * tuft)[:, None]
        tube(mesh, Q, r[-1] * np.array([0.7, 1.0, 1.05, 0.9, 0.6, 0.22]), sides=8, flat=flat, lobes=4, lobe=0.35, shade=shade, v=(0.6, 0.95), up=up)
    return C[-1], T[-1]


def ringlet(mesh, P, radius=0.013, spacing=0.042, sides=7, phase=0.0, shade=1.0, hull=None, tip=0.25, lobe=0.42, sway=0.004, per=4.0):
    """A corkscrew curl: a round lock with a groove winding down it."""
    size = np.linalg.norm(np.diff(P, axis=0), axis=1).sum(); wind = size / spacing; rows = int(np.clip(round(wind * per), 6, 44)); C = along(P[None], rows)[0]; T, S, N = frames(C)
    t = np.linspace(0, 1, rows); a = np.linspace(0, 2 * np.pi, sides, endpoint=False)[None] * np.ones((rows, 1)); turn = 2 * np.pi * wind * t + phase
    C = C + (S * np.cos(turn * 0.5)[:, None] + N * np.sin(turn * 0.5)[:, None]) * (sway * smoothstep(0, .25, t))[:, None]
    r = radius * np.interp(t, [0, 0.12, 0.8, 1], [0.6, 1, 0.95, tip])
    g = 0.5 + 0.5 * np.cos(a - turn[:, None]); rr = r[:, None] * (1 - lobe * (1 - g ** 0.6))
    o = S[:, None] * np.cos(a)[..., None] + N[:, None] * np.sin(a)[..., None]; Q = C[:, None] + o * rr[..., None]
    # the winding's slope along the lock
    slope = lobe * np.sin(a - turn[:, None]) * 0.75
    n = unit(o - T[:, None] * slope[..., None] + (0 if hull is None else hull[None, None] * 0.45))
    c = shade * (0.66 + 0.34 * g); uv = np.stack([a / 6.283 + turn[:, None] / 6.283, np.broadcast_to(0.35 + 0.4 * t[:, None], c.shape)], -1)
    mesh.grid(Q, n, uv, c, wrap=True)
    i = np.arange(sides); e = C[-1] + T[-1] * r[-1]; mesh.add(np.concatenate([Q[-1], [e]]), np.concatenate([n[-1], [T[-1]]]), np.concatenate([uv[-1], [[0, .8]]]), np.concatenate([c[-1], [shade * .9]]), np.stack([i, (i + 1) % sides, np.full(sides, sides)], -1))


def tiers(mesh, head, P, count, n=3, reach=0.52, rows=7, across=4, depth=0.004, taper=0.8, last_taper=0.45, ragged=0.2, lift=0.003, seed=1, spread=0.5, messy=0.0):
    """Short hair as feathers: rings of short locks from the hairline up to the whorl, each lying over the next one down."""
    V = P.shape[1]; H = along(P, 48); N = hull_normals(H, head.C); starts = np.linspace(1 - reach, 0, n)
    for q, a in enumerate(starts):
        b = min(1.0, a + reach + (0.0 if q == 0 else 0.04)); i0, i1 = int(a * 47), int(round(b * 47)); X = H[:, i0:i1 + 1]; t = np.linspace(0, 1, X.shape[1])
        X = X + N[:, i0:i1 + 1] * (lift * q * 0.55 + lift * smoothstep(0.3, 1, t) * (q > 0))[None, :, None]
        c = max(5, int(round(count * (1.0 - 0.55 * q / max(1, n - 1)))))
        locks(mesh, head, X, c, rows=rows, across=across, depth=depth, taper=last_taper if q == 0 else taper, ragged=ragged * (0.5 if q == 0 else 1), raise_=0.0015 + messy, seed=seed + q * 11, tip_from=0.4, overlap=0.18, spread=spread, root=0.80 if q < n - 1 else 0.72, v0=0.15 + .1 * q)
