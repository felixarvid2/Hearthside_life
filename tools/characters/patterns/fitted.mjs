// Singlets, straps and camisoles lie close to the skin. Their panels are laid
// out flat, then projected onto the body so the edges follow the shoulders and
// chest, with bone weights taken from the skin underneath.
import { clamp, drapeBones, mix, ramp } from './mesh.mjs';

const keys = { weight: 'weight', young: 'young', slim: 'build2' };

/** The torso and upper arms in one of the shapes used by the garment keys. */
export class Skin {
  constructor(root, shape) {
    this.tris = [];
    const joints = root.listSkins()[0].listJoints().map((n) => n.getName());
    for (const node of root.listNodes()) {
      const name = node.getName();
      if (!node.getMesh() || !/^Body_(chest|belly|hips|upperarm|neck)/.test(name)) continue;
      const names = node.getMesh().getExtras()?.targetNames ?? [];
      for (const prim of node.getMesh().listPrimitives()) {
        const pos = Array.from(prim.getAttribute('POSITION').getArray(), (v) => v * 1000);
        const [key] = Object.keys(keys).filter((k) => shape[k]);
        const at = names.indexOf(keys[key]);
        if (key && at < 0) throw Error('Missing body key ' + keys[key]);
        const delta = key && prim.listTargets()[at]?.getAttribute('POSITION');
        if (delta) delta.getArray().forEach((v, i) => { pos[i] += v * 1000; });
        const ji = prim.getAttribute('JOINTS_0'), jw = prim.getAttribute('WEIGHTS_0');
        const bones = (i) => {
          const a = ji.getElement(i, []), b = jw.getElement(i, []);
          return a.map((j, k) => [joints[j], b[k]]).filter(([, w]) => w > 0);
        };
        const index = prim.getIndices().getArray();
        for (let i = 0; i < index.length; i += 3) {
          const ids = [index[i], index[i + 1], index[i + 2]];
          const p = ids.map((v) => pos.slice(v * 3, v * 3 + 3));
          if (p.some((v) => v[1] > 1130)) this.tris.push({ p, ids, bones, arm: name.includes('arm') });
        }
      }
    }
  }

  /** Triangles by the 10 mm columns of x they touch, for cast(). */
  get columns() {
    if (this.byColumn) return this.byColumn;
    this.byColumn = new Map();
    for (const t of this.tris) {
      const xs = t.p.map((p) => p[0]);
      for (let k = Math.floor(Math.min(...xs) / 10); k <= Math.floor(Math.max(...xs) / 10); k++) {
        if (!this.byColumn.has(k)) this.byColumn.set(k, []);
        this.byColumn.get(k).push(t);
      }
    }
    return this.byColumn;
  }

  /** Distance from the spine to the side of the torso (the arms left out) in a level direction. */
  around(y, z, dx, dz) {
    let far = 0;
    for (const { p: [a, b, c], arm } of this.tris) {
      if (arm || (a[1] < y && b[1] < y && c[1] < y) || (a[1] > y && b[1] > y && c[1] > y)) continue;
      // Cut the triangle at this height, then cut that segment with the ray.
      const cut = [];
      for (const [p, q] of [[a, b], [b, c], [c, a]]) {
        if ((p[1] - y) * (q[1] - y) > 0 || p[1] === q[1]) continue;
        const t = (y - p[1]) / (q[1] - p[1]);
        cut.push([mix(p[0], q[0], t), mix(p[2], q[2], t) - z]);
      }
      if (cut.length < 2) continue;
      const [p, q] = cut, sp = p[0] * dz - p[1] * dx, sq = q[0] * dz - q[1] * dx;
      if (sp * sq > 0 || sp === sq) continue;
      const t = sp / (sp - sq);
      far = Math.max(far, mix(p[0], q[0], t) * dx + mix(p[1], q[1], t) * dz);
    }
    return far;
  }

  /** Where the skin is at a given x, seen from an axis inside the body. `angle` runs from front (0) over the top to the back (pi). */
  cast(x, y, z, angle) {
    const dy = Math.sin(angle), dz = Math.cos(angle);
    let best;
    for (const t of this.columns.get(Math.floor(x / 10)) ?? []) {
      const [a, b, c] = t.p;
      if ((a[0] < x && b[0] < x && c[0] < x) || (a[0] > x && b[0] > x && c[0] > x)) continue;
      const e = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], f = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
      const h = [dy * f[2] - dz * f[1], dz * f[0], -dy * f[0]];
      const det = e[0] * h[0] + e[1] * h[1] + e[2] * h[2];
      if (Math.abs(det) < 1e-6) continue;
      const s = [x - a[0], y - a[1], z - a[2]];
      const u = (s[0] * h[0] + s[1] * h[1] + s[2] * h[2]) / det;
      if (u < -1e-6 || u > 1 + 1e-6) continue;
      const q = [s[1] * e[2] - s[2] * e[1], s[2] * e[0] - s[0] * e[2], s[0] * e[1] - s[1] * e[0]];
      const v = (dy * q[1] + dz * q[2]) / det;
      if (v < -1e-6 || u + v > 1 + 1e-6) continue;
      const d = (f[0] * q[0] + f[1] * q[1] + f[2] * q[2]) / det;
      if (d > 0 && d < 250 && !(best?.d > d)) best = { d, t, w: [1 - u - v, u, v] };
    }
    if (!best) return null;
    const bones = {};
    best.t.ids.forEach((id, k) => {
      for (const [name, w] of best.t.bones(id)) bones[name] = (bones[name] ?? 0) + w * best.w[k];
    });
    return { d: best.d, bones };
  }
}

// Outline in mm: inner and outer strap edge on the shoulder, how far the
// armhole is cut in at the front and back, and the width of the binding.
const cuts = {
  f: { tank: [76, 117, 113, 116], racer: [72, 104, 98, 74], strap: [88, 103, 104, 112], halter: [56, 82, 88, 74], sport: [80, 112, 109, 104] },
  m: { tank: [94, 142, 138, 143], racer: [90, 128, 122, 92], strap: [108, 125, 128, 138], halter: [72, 104, 112, 92], sport: [96, 136, 132, 128] },
};

export function fittedCut(id) {
  if (id === 'halter_top') return 'halter';
  if (id === 'tank_racer') return 'racer';
  if (id === 'sport_bra_top') return 'sport';
  return ['camisole', 'dress_slip', 'sundress', 'nightgown'].includes(id) ? 'strap' : 'tank';
}

// Bridge the hollow between two points instead of shrink-wrapping it.
function bridge(xs, zs) {
  const hull = [];
  xs.forEach((x, i) => {
    while (hull.length > 1) {
      const [a, b] = hull.slice(-2);
      if ((zs[b] - zs[a]) * (x - xs[a]) > (zs[i] - zs[a]) * (xs[b] - xs[a])) break;
      hull.pop();
    }
    hull.push(i);
  });
  return xs.map((x, i) => {
    const k = hull.findIndex((h) => h >= i);
    const b = hull[k], a = hull[Math.max(0, k - 1)];
    return a === b ? zs[b] : mix(zs[a], zs[b], (x - xs[a]) / (xs[b] - xs[a]));
  });
}

/** Draw level rings close around the torso, as tight as a band that spans the hollows. */
export function wrapTorso(mesh, s, rings, ease, blend) {
  const axisZ = s.f ? -45 : -50;
  for (const ring of rings) {
    const pts = ring.map((v) => mesh.positions.slice(v * 3, v * 3 + 3).map((c) => c * 1000));
    const dirs = pts.map(([x, y, z]) => {
      const r = Math.hypot(x, z - axisZ);
      const dx = x / r, dz = (z - axisZ) / r;
      return { r, dx, dz, skin: s.skin.around(y, axisZ, dx, dz) + ease };
    });
    dirs.forEach((d, i) => {
      let far = d.skin;
      for (let a = 1; a < 9; a++) for (let b = 1; b < 9; b++) {
        const p = dirs[(i - a + dirs.length) % dirs.length], q = dirs[(i + b) % dirs.length];
        // Radius at which the chord from p to q crosses this direction.
        const ps = p.skin * (p.dx * d.dz - p.dz * d.dx), qs = q.skin * (q.dx * d.dz - q.dz * d.dx);
        if (ps * qs >= 0) continue;
        const t = ps / (ps - qs);
        far = Math.max(far, mix(p.skin * (p.dx * d.dx + p.dz * d.dz), q.skin * (q.dx * d.dx + q.dz * d.dz), t));
      }
      const r = mix(d.r, far, blend(pts[i][1]));
      mesh.positions[ring[i] * 3] = d.dx * r / 1000;
      mesh.positions[ring[i] * 3 + 2] = (axisZ + d.dz * r) / 1000;
    });
  }
}

/** Push cloth that has sunk into the torso back out of it. */
export function keepOutside(mesh, s, vertices, ease) {
  const axisZ = s.f ? -45 : -50;
  for (const v of vertices) {
    const [x, y, z] = mesh.positions.slice(v * 3, v * 3 + 3).map((c) => c * 1000), dz = z - axisZ, r = Math.hypot(x, dz);
    const free = s.skin.around(y, axisZ, x / r, dz / r) + ease;
    if (free <= r) continue;
    mesh.positions[v * 3] = x / r * free / 1000;
    mesh.positions[v * 3 + 2] = (axisZ + dz / r * free) / 1000;
  }
}

/** Let the cloth lie on the shoulder and turn with it. Without this a sleeve keeps its tube shape and stands up in a corner. */
export function settleShoulders(mesh, s, spec, arm) {
  const from = 90, room = spec.ease * (spec.outer ? .45 : .5) + 4;
  for (let v = 0; v < mesh.weights.length; v++) {
    const panel = mesh.seams[v * 4];
    if (panel !== 0 && panel !== 1) continue;
    const [px, y, z] = mesh.positions.slice(v * 3, v * 3 + 3).map((c) => c * 1000);
    const x = Math.abs(px);
    if (x < from || x > 420) continue;
    const [cy, cz] = arm(x), r = Math.hypot(y - cy, z - cz), angle = Math.atan2(y - cy, z - cz);
    const w = ramp(from, from + 50, x) * ramp(420, 300, x) * ramp(-.35, .45, Math.sin(angle));
    if (!w) continue;
    const hit = s.skin.cast(x, cy, cz, angle);
    if (!hit) continue;
    const at = mix(r, Math.min(Math.max(r, hit.d + 4), hit.d + room), w);
    mesh.positions[v * 3 + 1] = (cy + Math.sin(angle) * at) / 1000;
    mesh.positions[v * 3 + 2] = (cz + Math.cos(angle) * at) / 1000;
    const bones = {};
    for (const [k, q] of Object.entries(mesh.weights[v])) bones[k] = q * (1 - w);
    for (const [k, q] of Object.entries(hit.bones)) {
      const name = px < 0 ? k.replace(/_l$/, '_r') : k;
      bones[name] = (bones[name] ?? 0) + q * w;
    }
    mesh.weights[v] = bones;
  }
}

const N = 48, first = 7, last = 17;

/** Panels above the underarm, continuing the tube whose top rings are `tube`. */
export function singlet(mesh, s, spec, tube, { front, back }) {
  const base = tube.at(-1);
  const { f, skin } = s;
  const kind = fittedCut(spec.id);
  const [inner, outer, cutFront, cutBack] = cuts[f ? 'f' : 'm'][kind];
  const strappy = kind === 'strap';
  const ease = (f ? 6 : 9) + spec.ease * .3;
  const axis = { y: f ? 1392 : 1430, z: f ? -45 : -50 };
  const at = (v) => mesh.positions.slice(v * 3, v * 3 + 3).map((c) => c * 1000);
  const angle = (col) => mix(.62, Math.PI - .55, (col - first) / (last - first));
  const shoulderY = (x, a) => axis.y + (skin.cast(x, axis.y, axis.z, a)?.d ?? 90) * Math.sin(a);
  const [frontY, backY] = [shoulderY(outer, angle(first)), shoulderY(outer, angle(last))];
  const square = spec.neck === 'square';
  const band = strappy ? 12 : 20;

  // Look at the panel from the front, and gradually from above where the shoulder rounds off.
  const view = (y, forward) => {
    const up = .85 * ramp(axis.y + 10, frontY + 25, y);
    return forward ? up : Math.PI - up;
  };
  // The tube below may not cut through the shoulder blades or the sides.
  keepOutside(mesh, s, tube.flat(), ease);

  // One ring of the layout: t runs from the underarm to the armhole edge (1)
  // and then on to the neck edge (2).
  const layout = (t, col) => {
    const over = col >= first && col <= last;
    const rise = clamp(t), trim = clamp(t - 1);
    if (over) return { x: mix(outer, inner, trim), angle: angle(col) };
    const forward = col < first;
    const c = forward ? col / first : (N / 2 - col) / (N / 2 - last);
    const [bx, by] = at(base[col]);
    const top = forward ? frontY : backY;
    const depth = Math.min(forward ? front : back, top - (!forward ? 12 : spec.neck === 'crew' ? 16 : 42));
    const cut = forward ? cutFront : cutBack;
    // Armhole: curves in from the side, then up to the strap.
    const edge = mix(mix(at(base[forward ? first : last])[0], cut, Math.sin(rise * Math.PI / 2)), outer, rise ** 3);
    const curve = spec.neck === 'v' && forward ? c : square && forward ? c ** 5 : 1 - Math.cos(c * Math.PI / 2);
    const x = mix(mix(bx, edge * Math.pow(c, mix(1, square ? .62 : .8, rise)), ramp(0, .3, rise)), inner * (square && forward ? Math.pow(c, .62) : spec.neck === 'v' && forward ? c : Math.sin(c * Math.PI / 2)), trim);
    const neck = mix(depth, top, curve);
    const y = mix(by, mix(neck - band * (1 - c * .5), neck, trim), rise);
    return { x, y, angle: view(y, forward) };
  };

  const rows = [];
  const steps = [...[1, 2, 3, 4, 5, 6, 7, 8, 9].map((i) => i / 9), 1.16, 1.24, 1.9, 2];
  const start = base.map(at);
  const under = Array.from({ length: N / 2 + 1 }, (_, col) => {
    const [x, y, z] = start[col], forward = col <= first;
    if (col > first && col < last) return z;
    const hit = skin.cast(x, y, axis.z, forward ? 0 : Math.PI);
    return hit ? axis.z + (hit.d + ease) * (forward ? 1 : -1) : z;
  });
  for (const t of steps) {
    const flat = [];
    for (let col = 0; col <= N / 2; col++) {
      if (t < 1 && col > first && col < last) { flat.push(null); continue; }
      const p = layout(t, col);
      // Below the strap the armhole edge climbs a straight line, still seen from the front or back.
      if (p.y === undefined && t < 1) {
        const forward = col === first;
        const [bx, by] = start[col];
        const cut = forward ? cutFront : cutBack;
        p.x = mix(mix(bx, cut, Math.sin(t * Math.PI / 2)), outer, t ** 3);
        p.y = mix(by, forward ? frontY : backY, t);
        p.angle = view(p.y, forward);
      }
      const sine = Math.sin(p.angle), cosine = Math.cos(p.angle);
      const extra = ease + (t > 1.2 && t < 2 ? 1.6 : 0);
      let oy = p.y ?? axis.y, hit, d = 0;
      for (let k = 0; k < (p.y === undefined ? 1 : 6); k++) {
        if (p.y !== undefined) oy = p.y - d * sine;
        hit = skin.cast(p.x, oy, axis.z, p.angle) ?? hit;
        d = (hit?.d ?? 80) + extra;
      }
      const soft = 1 - ramp(.05, .5, sine);
      flat.push({ x: p.x, y: oy + d * sine, z: axis.z + d * cosine, bones: hit?.bones, soft: p.y === undefined ? 0 : soft });
    }
    // Let the cloth span the chest and the spine.
    for (const range of [[0, first], [last, N / 2]]) {
      const part = flat.slice(range[0], range[1] + 1).filter((p) => p?.soft);
      if (part.length < 3) continue;
      const sign = range[0] ? -1 : 1;
      const both = [...part.map((p) => [-p.x, p.z * sign]), ...part.map((p) => [p.x, p.z * sign])].sort((a, b) => a[0] - b[0]);
      const z = bridge(both.map((p) => p[0]), both.map((p) => p[1]));
      for (const p of part) {
        const k = both.findIndex((q) => q[0] === p.x);
        p.z = mix(p.z, z[k] * sign, .85 * p.soft);
      }
    }
    const row = [];
    for (let i = 0; i < N; i++) {
      const col = Math.min(i, N - i), p = flat[col];
      if (!p) { row.push(-1); continue; }
      const side = i <= N / 2 ? 1 : -1;
      const q = [p.x * side, p.y, p.z];
      const join = ramp(.55, 0, t);
      if (join) q[2] += join * (start[i][2] - under[col]);
      const bones = {};
      const add = (set, w) => { for (const [k, v] of Object.entries(set)) if (v * w > 0) bones[k] = (bones[k] ?? 0) + v * w; };
      const mirrored = Object.fromEntries(Object.entries(p.bones ?? {}).map(([k, v]) => [side < 0 ? k.replace(/_l$/, '_r') : k, v]));
      add(drapeBones(f, ...q), p.bones ? join : 1);
      if (p.bones) add(mirrored, 1 - join);
      const binding = t >= 1 ? (2 - t) * (col >= first && col <= last ? (outer - inner) : band) : band + (1 - t) * 90;
      const armEdge = col <= last && col >= first ? 0 : Math.abs(col < first ? first - col : col - last) * 16;
      row.push(mesh.vertex(q, bones, 0, q[1] - spec.hem, binding, t > 1 ? 500 : armEdge));
    }
    rows.push(row);
  }
  let prev = base;
  rows.forEach((row, j) => {
    mesh.strip(prev, row, { skip: (i) => steps[j] <= 1 && Math.abs(Math.min(i + .5, N - i - .5) - N / 4) < 5 });
    prev = row;
  });
}
