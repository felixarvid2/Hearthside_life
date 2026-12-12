import { intervals, mix, ramp, round, sample, tau, torsoBones } from './mesh.mjs';
import { torso } from './shirt.mjs';

// Hem height, half-width at ankle, upper leg allowance, waistband height.
// Width is measured across the finished leg, before applying a body morph.
const styles = {
  trousers_straight: [121, 82, 13, 1102],
  jeans_flared: [103, 113, 9, 1096],
  shorts_mid: [670, 82, 16, 1082],
  bermuda: [570, 87, 19, 1100],
  bike_shorts: [604, 42, 3, 1128],
  capri: [338, 56, 7, 1112],
  cargo_shorts: [580, 97, 23, 1090],
  chinos: [156, 71, 13, 1097],
  culottes: [387, 117, 21, 1146],
  hot_pants: [788, 60, 6, 1054],
  jeans_low_rise: [117, 67, 9, 1045],
  jeans_slim: [138, 50, 5, 1105],
  jeans_straight: [118, 79, 10, 1100],
  joggers: [147, 54, 18, 1100],
  leggings: [124, 38, 2, 1140],
  shorts_short: [748, 90, 12, 1082],
  sweatpants: [128, 68, 22, 1110],
  track_pants: [142, 62, 16, 1092],
  trousers_high: [152, 72, 10, 1165],
  trousers_wide: [106, 110, 22, 1154],
  trail_cargos: [147, 67, 26, 1092],
  skort: [757, 83, 7, 1072],
  overalls: [121, 82, 17, 1166],
  dungaree_shorts: [697, 81, 19, 1166],
  bodysuit: [799, 48, 3, 1166],
  boilersuit: [144, 78, 20, 1166],
  jumpsuit: [103, 96, 17, 1166],
  jumpsuit_sleeve: [120, 84, 16, 1166],
  romper: [710, 68, 11, 1166],
  tracksuit: [142, 60, 16, 1166],
  star_pyjamas: [156, 56, 17, 1166],
};

export function trouserSpec(id) {
  if (!styles[id]) return null;
  const [hem, width, room, waist] = styles[id];
  const elastic = ['joggers', 'sweatpants', 'tracksuit', 'star_pyjamas', 'track_pants', 'trail_cargos'].includes(id);
  const wide = ['trousers_wide', 'culottes', 'jumpsuit'].includes(id);
  return { id, hem, width, room, waist, elastic, wide };
}

// Leg axes drift slightly forward at the knee in the bind pose.
// Rows are [height, x, z, half width, half depth].
const legA = [
  [90, 119, -77, 42, 56], [160, 125, -86, 35, 48], [280, 128, -84, 50, 60],
  [390, 125, -81, 65, 77], [470, 125, -66, 59, 71], [548, 118, -45, 59, 76],
  [625, 116, -41, 69, 84], [695, 114, -35, 79, 96], [765, 107, -29, 90, 103],
  [860, 99, -25, 94, 103],
];
const legB = [
  [85, 117, -83, 36, 48], [167, 116, -89, 36, 44], [273, 119, -91, 52, 59],
  [364, 119, -91, 63, 71], [448, 114, -79, 59, 69], [521, 107, -54, 57, 67],
  [611, 108, -30, 66, 73], [693, 114, -24, 83, 88], [770, 108, -17, 96, 101],
  [860, 104, -29, 104, 119],
];

export function legBones(f, side, h) {
  const suffix = side > 0 ? '_l' : '_r';
  const thigh = ramp(f ? 447 : 466, f ? 593 : 632, h);
  const pelvis = ramp(772, 978, h) * .68;
  return { pelvis, ['thigh' + suffix]: thigh - pelvis, ['calf' + suffix]: 1 - thigh };
}

function legRow(mesh, s, spec, side, h, top) {
  const { f, weight, young, slim } = s;
  const { id, hem, room, width, elastic, wide, waist } = spec;
  const [axis, z, rx, rz] = sample(f ? legB : legA, h);
  const distance = h - hem;
  const fall = ramp(f ? 525 : 555, 130, h);
  const upper = ramp(455, 684, h);
  const taper = ramp(hem + 85, hem + 43, h);
  const end = elastic ? taper : fall;
  const shape = weight * (5 + 11 * upper) - (slim * 12 + young * 6) * ramp(155, 379, h);
  const cuff = Math.min(elastic ? 47 : hem > 500 ? 30 : 19, (822 - hem) * .46);
  const pressed = (distance < .5 || Math.abs(distance - cuff) < .5) ? 1 : 0;
  const clearance = ramp(120, 0, distance) * (hem > 300 ? 10 : 4);
  let radial = mix(rx + room, width, end);
  if (wide) radial = mix(width, rx + room, ramp(414, 840, h));
  if (id === 'jeans_flared') radial = mix(radial, 112 + .026 * (120 - h), fall);
  const sideRoom = radial + shape - pressed + clearance;
  const depth = mix(rz + room, width + 10, end) + shape - pressed + (wide ? 15 * (1 - fall) : 0) + clearance;
  const centre = axis + (f ? -6 : -5) * (slim + young) * upper;
  const row = [];
  for (let i = 0; i < 32; i++) {
    // Match the half-waist arc and return along the eight-vertex inseam.
    const a = (i - 4) * tau / 32;
    const c = Math.cos(a), t = Math.sin(a);
    const knee = Math.exp(-(((h - (f ? 512 : 545)) / 89) ** 2));
    const ankle = Math.exp(-(((distance - 85) / 57) ** 2));
    const wrinkle = (room > 4 ? 1 : .35) * (knee * 3.4 + ankle * 2.7) *
      Math.sin(h * .085 + 2.2 * c + 1.7 * t) * ramp(26, 48, distance);
    const q = round(t, wide ? .87 : .94);
    const reach = q < 0 ? Math.min(sideRoom, centre - 2) : sideRoom;
    const x = centre + (reach + wrinkle) * q;
    const p = [x * side, h, z + (depth + wrinkle) * round(c, .94)];
    // A continuous curve from the leg opening into the crotch bridge.
    const connect = ramp(Math.max(711, hem + 4), 872, h);
    const to = top[i] * 3;
    for (let k = 0; k < 3; k++) p[k] = mix(p[k], mesh.positions[to + k] * 1000, connect * .64);
    row.push(mesh.vertex(p, legBones(f, side, h), 2, distance, waist - h, (a - Math.PI / 2) * reach));
  }
  return row;
}

export function trousers(mesh, s, spec) {
  const { f } = s;
  const { hem, room, waist, elastic } = spec;
  const height = 869;
  const heights = [...intervals(height, waist - 62, 24), waist - 46, waist - 41, waist - 36, waist - 6, waist];
  let prev, hip;
  for (const h of heights) {
    const row = [];
    const band = waist - h;
    const [w, b, d] = torso(s, h);
    const seat = ramp(1065, 906, h);
    const extra = (room * seat * .62 + 5) + (band < 41 ? 3 : 0) - (band === 0 ? 1.8 : 0);
    const width = w + extra + (1 - seat) * 2;
    const back = b - extra + (f ? 0 : 11 * seat);
    const front = d + extra + (hem > 740 ? 17 : 5) * seat;
    for (let i = 0; i < 48; i++) {
      const a = i * tau / 48, x = Math.sin(a), z = Math.cos(a);
      const dip = ramp(937, height, h) * Math.pow(Math.abs(z), 3);
      const p = [
        width * round(x, .92),
        h - 24 * dip - (1 - seat) * (z * 7 + 4 * x * x),
        mix(back, front, .5 + .5 * round(z, .80 - .14 * seat)) + (z > 0 ? -9 : 10) * dip,
      ];
      const bones = torsoBones(f, ...p);
      row.push(mesh.vertex(p, bones, 2, h - hem, band, (Math.min(i, 48 - i) - 12) * 24));
    }
    if (prev) mesh.strip(prev, row);
    else hip = row;
    prev = row;
  }

  // The split is sewn through the centre. The left and right legs share
  // the same bridge vertices, so a wide stride doesn't open up the seam.
  const bridge = [];
  for (let i = 1; i < 8; i++) {
    const t = i / 8;
    const h = 845 - Math.sin(Math.PI * t) * (17 + room * .32);
    const z = mix(mesh.positions[hip[24] * 3 + 2], mesh.positions[hip[0] * 3 + 2], t) * 1000;
    bridge.push(mesh.vertex([0, h, z], { pelvis: .28, thigh_l: .36, thigh_r: .36 }, 2, h - hem, waist - h));
  }
  const cuff = Math.min(elastic ? 47 : hem > 500 ? 30 : 19, (822 - hem) * .46);
  const length = Math.max(hem + cuff + 12, 814);
  const leg = [hem, hem + 4, hem + cuff - 3, hem + cuff, hem + cuff + 4,
    ...intervals(hem + cuff + 10, length, 23)];
  for (const side of [-1, 1]) {
    const top = [...Array.from({ length: 25 }, (_, i) => hip[(48 + i * side) % 48]), ...bridge];
    prev = null;
    for (const h of leg) {
      const row = legRow(mesh, s, spec, side, h, top);
      if (prev) mesh.strip(prev, row, { reverse: side < 0 });
      else {
        const [x, z] = sample(f ? legB : legA, hem);
        const inside = row.map((v) => {
          const px = mesh.positions[v * 3] * 1000, pz = mesh.positions[v * 3 + 2] * 1000;
          const p = [mix(px, x * side, .10), hem + 2, mix(pz, z, .10)];
          return mesh.vertex(p, mesh.weights[v], 2, -2, waist - hem, 500);
        });
        mesh.strip(inside, row, { reverse: side < 0 });
      }
      prev = row;
    }
    mesh.strip(prev, top, { reverse: side < 0 });
  }
}
