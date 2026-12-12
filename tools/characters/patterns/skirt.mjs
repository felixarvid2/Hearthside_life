import { clamp, drapeBones, intervals, mix, ramp, round, tau } from './mesh.mjs';
import { torso } from './shirt.mjs';

// Hem, flare at the hem, number and depth of folds. Volumes stay in a
// common range at the hip so the waistband can join any of the bodices.
const specs = {
  skirt_aline: [685, 66, 9, 8],
  skirt_flared: [715, 108, 11, 19],
  skirt_maxi: [221, 100, 12, 14],
  skirt_midi: [517, 75, 12, 9],
  skirt_mini: [804, 27, 8, 4],
  skirt_pencil: [641, 1, 6, 2],
  skirt_tiered: [387, 125, 14, 14],
  skort: [744, 38, 10, 7],
  pleated_skirt: [613, 90, 16, 16],
  dress_aline: [622, 84, 11, 11],
  dress_long_sleeve: [532, 58, 9, 9],
  dress_maxi: [177, 108, 12, 17],
  dress_mini: [778, 48, 9, 7],
  dress_off_shoulder: [562, 99, 11, 15],
  dress_sheath: [638, 4, 6, 3],
  dress_shirt: [668, 49, 8, 7],
  dress_slip: [564, 29, 9, 7],
  dress_tshirt: [598, 42, 8, 5],
  dress_wrap: [576, 71, 8, 13],
  citrus_dress: [566, 104, 10, 17],
  cocktail_dress: [735, 16, 10, 4],
  gown: [113, 157, 14, 21],
  kaftan: [286, 87, 10, 13],
  nightgown: [291, 80, 11, 12],
  pinafore_dress: [667, 65, 9, 8],
  sundress: [572, 91, 13, 14],
};

export function skirtSpec(id) {
  if (!specs[id]) return null;
  const [hem, flare, folds, depth] = specs[id];
  return { id, hem, flare, folds, depth, waist: id === 'skirt_mini' ? 1110 : 1155 };
}

export function skirt(mesh, s, spec) {
  const { id, hem, flare, folds, depth, waist } = spec;
  const { f, weight, young, slim } = s;
  const pleats = id === 'pleated_skirt';
  const tiers = id === 'skirt_tiered';
  const heights = [hem, hem + 5, hem + 17, hem + 21, ...intervals(hem + 35, waist - 62, 33),
    waist - 47, waist - 42, waist - 37, waist - 6, waist];
  const segments = pleats ? folds * 6 : Math.max(48, folds * 5);
  let prev;
  for (const h of heights) {
    const row = [];
    const band = waist - h;
    const t = clamp((waist - 51 - h) / (waist - 51 - hem));
    const drop = ramp(1030, 860, h);
    const start = ramp(waist - 30, 956, h);
    const [w, b, d] = torso(s, h);
    const ease = 17 + 5 * start + (band < 42 ? 3 : 0);
    const size = (weight * 17 - slim * 14 - young * 9);
    const edge = (h === hem ? -2 : 0) + (tiers ? 9 * (1 - (t * 3) % 1) * start : 0);
    const width = mix(w + ease, (f ? 228 : 214) + size, drop);
    const front = mix(d + ease + 12 * start, 153 + size, drop);
    const back = mix(b - ease, -184 - size, drop);
    const fall = flare * t ** 1.75;
    for (let i = 0; i < segments; i++) {
      const a = i * tau / segments;
      const phase = a * folds + (pleats ? 0 : .35 * Math.sin(3 * a) + .57 * t);
      const rib = pleats ? round(Math.cos(phase), .52) : .81 * Math.cos(phase) + .19 * Math.sin(phase * 2);
      const gather = rib * depth * Math.pow(t, .8);
      const x = (width + fall + edge + gather) * round(Math.sin(a), .94);
      const z = .5 * (front + back) + (.5 * (front - back) + fall * .85 + edge + gather) * round(Math.cos(a), .83);
      const y = h + t * (gather * .17 + Math.cos(a) * (id === 'dress_wrap' ? 18 : 4));
      row.push(mesh.vertex([x, y, z], drapeBones(f, x, y, z), 3, h - hem, band, rib * 100));
    }
    if (prev) mesh.strip(prev, row);
    prev = row;
  }
}
