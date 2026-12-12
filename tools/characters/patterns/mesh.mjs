// Pattern coordinates are millimetres in the UAL bind pose. Rings run from
// centre front around the character's left side, then up towards the neck.
import { BufferGeometry, Float32BufferAttribute } from 'three';

export const tau = 2 * Math.PI;
export const mix = (a, b, t) => a + (b - a) * t;
export const clamp = (x) => Math.min(1, Math.max(0, x));
export function ramp(a, b, x) {
  const t = clamp((x - a) / (b - a));
  return t * t * (3 - 2 * t);
}
export const round = (x, p) => Math.sign(x) * Math.pow(Math.abs(x), p);
export function sample(rows, x) {
  let i = 1;
  while (i < rows.length - 1 && x > rows[i][0]) i++;
  const a = rows[i - 1], b = rows[i];
  const t = clamp((x - a[0]) / (b[0] - a[0]));
  return a.slice(1).map((v, k) => mix(v, b[k + 1], t));
}

export function intervals(a, b, spacing) {
  const steps = Math.max(1, Math.round(Math.abs(b - a) / spacing));
  return Array.from({ length: steps + 1 }, (_, i) => mix(a, b, i / steps));
}

// Sparse guide curves for the two bind poses. Smooth blends avoid sharp
// changes at the armhole, where a sleeve crosses three different joints.
export function torsoBones(f, x, y, z) {
  const side = x > 0 ? 'l' : 'r';
  const w = Math.abs(x);
  const h = y + (f ? 38 : 0);
  const [hip, s1, s2] = sample([[935, .7, .07, 0], [1035, .61, .32, .03],
    [1110, .35, .51, .14], [1160, .15, .51, .31], [1230, .01, .2, .62],
    [1300, 0, .07, .42], [1380, 0, 0, .15], [1430, 0, 0, 0]], h);
  const u = w * (f ? 1.22 : 1);
  const arm = ramp(119, 270, u) * ramp(1280, 1430, h);
  const collar = ramp(1350, 1520, h) * ramp(0, 123, u) * 0.84;
  const neck = ramp(1480, 1595, h) * ramp(145, 30, u);
  const spine = (1 - collar) * (1 - arm) * (1 - neck);
  const thigh = ramp(1070, 860, y) * ramp(0, 95, w) * 0.63;
  return { pelvis: hip * (1 - thigh), spine_01: s1, spine_02: s2,
    spine_03: (1 - s1 - s2 - hip) * spine,
    ['thigh_' + side]: thigh, ['upperarm_' + side]: arm,
    ['clavicle_' + side]: collar * (1 - arm) * (1 - neck), neck_01: neck * (1 - arm) };
}

export function armBones(f, x) {
  const side = x > 0 ? 'l' : 'r';
  const t = ramp(f ? 316 : 371, f ? 448 : 506, Math.abs(x));
  return { ['upperarm_' + side]: 1 - t, ['lowerarm_' + side]: t };
}

export class Pattern {
  positions = [];
  seams = [];
  weights = [];
  indices = [];

  // Seam distances stay in the original panels, independent of body shape.
  vertex(p, bones, panel, hem, neck = 500, facing = 500) {
    this.positions.push(...p.map((c) => c / 1000));
    this.seams.push(panel, hem / 1000, neck / 1000, facing / 1000);
    this.weights.push(bones);
    return this.weights.length - 1;
  }

  strip(a, b, { closed = true, reverse = false, skip } = {}) {
    if (a.length !== b.length) throw Error('Unequal panel widths');
    for (let i = 0; i < a.length - (closed ? 0 : 1); i++) {
      if (skip?.(i)) continue;
      const j = (i + 1) % a.length;
      const [p, q, r, s] = [a[i], a[j], b[j], b[i]];
      if (reverse) this.indices.push(p, r, q, p, s, r);
      else this.indices.push(p, q, r, p, r, s);
    }
  }

  get normals() {
    const geo = new BufferGeometry();
    geo.setIndex(this.indices);
    geo.setAttribute('position', new Float32BufferAttribute(this.positions, 3));
    geo.computeVertexNormals();
    return geo.getAttribute('normal').array;
  }
}

// Reuse the shipped CC0 skin, material names and inverse bind matrices.
// Write only the three shape keys used by garments (no empty face keys).
export function writePanels(doc, mesh, shapes, material) {
  const [base, ...targets] = shapes;
  const buffer = doc.getRoot().listBuffers()[0];
  const bones = new Map(doc.getRoot().listSkins()[0].listJoints().map((n, i) => [n.getName(), i]));
  const attr = (type, data, ArrayType = Float32Array) =>
    doc.createAccessor().setBuffer(buffer).setType(type).setArray(new ArrayType(data));
  const indices = [], weights = [];
  for (const w of base.weights) {
    const pairs = Object.entries(w).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]).slice(0, 4);
    const total = pairs.reduce((s, p) => s + p[1], 0);
    if (!total) throw Error('Unbound vertex');
    for (let i = 0; i < 4; i++) {
      const [name, weight] = pairs[i] ?? ['root', 0];
      if (!bones.has(name)) throw Error('Missing joint ' + name);
      indices.push(bones.get(name));
      weights.push(weight / total);
    }
  }
  const normal = base.normals;
  const prim = doc.createPrimitive().setMaterial(material)
    .setIndices(attr('SCALAR', base.indices, Uint16Array))
    .setAttribute('POSITION', attr('VEC3', base.positions))
    .setAttribute('NORMAL', attr('VEC3', normal))
    .setAttribute('_SEAM', attr('VEC4', base.seams))
    .setAttribute('JOINTS_0', attr('VEC4', indices, Uint8Array))
    .setAttribute('WEIGHTS_0', attr('VEC4', weights));
  for (const [i, shape] of targets.entries()) {
    if (shape.positions.length !== base.positions.length) throw Error('Morph changed topology');
    const delta = (a, b) => attr('VEC3', a.map((v, i) => v - b[i]));
    prim.addTarget(doc.createPrimitiveTarget(['weight', 'young', 'build2'][i])
      .setAttribute('POSITION', delta(shape.positions, base.positions))
      .setAttribute('NORMAL', delta(shape.normals, normal)));
  }
  mesh.addPrimitive(prim).setWeights([0, 0, 0]);
}

// A continuous hem has to follow both legs. The middle blends between
// thighs, the side panels travel with the closer knee. Don't let a coat
// or a long skirt rotate like rigid trousers at the ankle.
export function drapeBones(f, x, y, z) {
  if (y >= 1025) return torsoBones(f, x, y, z);
  const a = ramp(1025, 800, y);
  const left = ramp(-95, 95, x);
  const attached = mix(.29 * ramp(0, 95, Math.abs(x)), .96, a);
  const calf = .62 * ramp(570, 190, y);
  const local = mix(left, .5, .15 * ramp(780, 260, y));
  return {
    pelvis: (1 - attached) * (.68 + .32 * a),
    spine_01: (1 - attached) * .32 * (1 - a),
    thigh_l: attached * local * (1 - calf), thigh_r: attached * (1 - local) * (1 - calf),
    calf_l: attached * local * calf, calf_r: attached * (1 - local) * calf,
  };
}
