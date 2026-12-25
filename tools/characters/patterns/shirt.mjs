import { keepOutside, settleShoulders, singlet, wrapTorso } from './fitted.mjs';
import { armBones, drapeBones, clamp, intervals, mix, ramp, round, sample, tau, torsoBones } from './mesh.mjs';

// Each row is [height, half width, back, front] in mm. Bridge the space
// beneath the chest instead of following every hollow of the skin mesh.
const broad = [
  [900, 187, -152, 100], [980, 175, -154, 101], [1050, 159, -134, 108],
  [1110, 153, -106, 113], [1170, 149, -100, 114], [1230, 161, -123, 123],
  [1280, 181, -149, 133], [1320, 195, -161, 133], [1370, 196, -165, 131],
  [1420, 198, -166, 115], [1480, 198, -155, 78], [1540, 173, -137, 29],
];
const narrow = [
  [900, 208, -171, 90], [980, 188, -164, 87], [1040, 165, -134, 94],
  [1100, 137, -91, 98], [1160, 120, -77, 110], [1220, 126, -85, 130],
  [1280, 139, -107, 151], [1320, 151, -120, 157], [1360, 158, -131, 146],
  [1400, 162, -134, 98], [1440, 163, -128, 49], [1490, 140, -112, 6],
];

export function torso(s, h) {
  const { f, weight, young, slim } = s;
  const [width, back, front] = sample(f ? narrow : broad, h);
  const waist = ramp(990, 1110, h) * ramp(1300, 1140, h);
  const chest = ramp(1190, 1310, h) * ramp(1460, 1340, h);
  const seat = ramp(1120, 970, h);
  const w = weight * (14 + 10 * waist + 4 * seat) * ramp(1560, 1370, h);
  return [
    width + w + waist * (young * 12 + slim * 6) - (seat * 12 + chest * (f ? 3 : 15)) * (slim + young * .65),
    back - w - waist * (young * 31 + slim * 18) + seat * (young * 36 + slim * 29) + chest * slim * 8,
    front + w + waist * (young * 18 + slim * 11) - chest * (young * (f ? 34 : 14) + slim * 21),
  ];
}

const armA = [[220, 1450, -76, 91], [280, 1441, -76, 83], [340, 1431, -73, 78],
  [400, 1431, -72, 71], [450, 1440, -78, 70], [505, 1443, -82, 72],
  [555, 1444, -85, 65], [615, 1445, -81, 51], [682, 1448, -66, 41]];
const armB = [[180, 1410, -55, 62], [247, 1408, -54, 53], [305, 1412, -50, 50],
  [378, 1415, -50, 49], [431, 1416, -55, 54], [478, 1416, -55, 49],
  [545, 1417, -55, 39], [605, 1418, -52, 33]];

export function shirtSpec(g, cut, f) {
  const { id, slot, tags = [] } = g;
  const outer = slot === 'outer';
  const hood = id.startsWith('hoodie') || ['parka', 'raincoat', 'windbreaker'].includes(id);
  const rib = hood || id.startsWith('sweater') || ['cloud_knit', 'sweatshirt', 'college_jacket', 'bomber', 'tracksuit'].includes(id);
  const fit = tags.includes('tank') || ['turtleneck', 'sport_bra_top', 'mock_neck', 'tube_top', 'bodysuit'].includes(id);
  const puff = id.startsWith('puffer') || id === 'quilt_vest';
  const bib = ['romper', 'overalls', 'dungaree_shorts', 'pinafore_dress'].includes(id);
  const folded = ['polo_like', 'rugby_top', 'blouse_long', 'dress_shirt', 'boilersuit'].includes(id);
  const neck = bib ? 'crew' : cut.neck?.kind ?? 'crew';
  const sleeve = bib ? .27 : cut.sleeve ?? (id === 'tshirt_crew' ? .4 : 1);
  const sleeveEnd = sleeve <= 0 ? 0 : mix(f ? 188 : 235, f ? 603 : 676, sleeve);
  const ease = outer ? (puff ? 48 : 34) : fit ? 6 : rib ? 18 : tags.includes('blouse') ? 13 : 11;
  const hem = {
    tunic: 857, peplum_top: 1000, sport_bra_top: 1220, wrap_top: 1140,
    parka: 725, trench_coat: 500, raincoat: 680, kimono_jacket: 821,
    cardigan_long: 630, blazer: 875, jacket_open: 958, cardigan: 966, bomber: 1055,
    college_jacket: 1031, puffer: 995, puffer_vest: 1007, denim_jacket: 1060,
    quilt_vest: 1020, shacket: 963, waistcoat: 1030, windbreaker: 975,
    hoodie_pullover: 1007, hoodie_up: 993, league_jersey: 978, sunset_tee: 999,
  }[id] ?? (slot === 'full' ? 1138 : tags.includes('crop') ? 1186 : rib ? 1030 : 1020);
  return { id, folded, onePiece: slot === 'full', outer, rib, puff, hood, neck, sleeveEnd, ease, hem, open: cut.open_front ?? 0, flare: cut.sleeve_flare ?? 0 };
}

/** Height of the finished neckline at the side of the neck. */
export const neckTop = (f) => f ? 1511 : 1580;

const N = 48;
const armStart = 7, armEnd = 17, rows = 7;

function sleeve(mesh, s, spec, rim, sign) {
  const { f, slim, young, weight } = s;
  const { id, rib, outer, sleeveEnd: end, ease, flare } = spec;
  const start = f ? 204 : 248;
  const length = end - start;
  const n = rim.length;
  const cuff = Math.min(length * .4, rib ? 53 : 21);
  const offsets = [0, 4, cuff - 3, cuff, cuff + 5, ...intervals(cuff + 14, length, 29)].reverse();
  let prev = spec.neck === 'off' ? [] : rim;
  for (const distance of offsets) {
    const x = end - distance;
    const [y, z, r] = sample(f ? armB : armA, x);
    const wrist = ramp(start, end, x);
    const strength = ramp(f ? 580 : 669, start + 40, x);
    const shape = f ? 0 : (young * 3 + slim * 19) * (0.25 + .75 * strength);
    const band = ramp(cuff + 24, cuff - 2, distance);
    const bell = id === 'sailor_blouse' ? 46 : flare * 1000;
    const extra = ease * (outer ? .44 : .68) + weight * (5 + strength * 6) - shape
      + (id === 'cloud_knit' ? 17 : rib ? 5 : 2) * (1 - band) * (.6 + .4 * wrist)
      + bell * wrist * wrist - (rib ? 7 : 1) * band;
    const radius = r + extra - (f ? 2 : 5) * ramp(start, start + 75, x) + (distance === 0 || distance === cuff ? -2 : 0);
    const row = rim.map((_, i) => {
      // From the low front corner around the underarm to the back.
      const a = (i - (armEnd - armStart) / 2) * tau / n;
      const crease = (1 - band) * Math.sin(x * .051 + 2.4 * Math.sin(a)) * Math.sin(wrist * Math.PI) * 2.3;
      const rad = radius + crease;
      const p = [x * sign, y - Math.cos(a) * rad, z - Math.sin(a) * rad * .95];
      return mesh.vertex(p, armBones(f, p[0]), 1, distance, 500, (distance - cuff));
    });
    if (prev.length) mesh.strip(prev, row, { reverse: sign < 0 });
    prev = row;
  }
}

// Lay out the neckline in 3D. A V is lower only at centre front. The collar
// binding follows that curve, including around the back of the neck.
function neckline(spec, s, a) {
  const { neck, outer, rib } = spec;
  const { f, weight } = s;
  const low = neck === 'scoop' || neck === 'square' || neck === 'v';
  const tall = neck === 'turtle' || neck === 'mock';
  const r = (f ? 62 : 77) + weight * 6 + (low ? 17 : 0) + (outer ? 13 : rib ? 4 : 0) - (tall ? (f ? 5 : 3) : 0);
  const b = Math.cos(a);
  const fore = Math.max(0, b);
  const v = 1 - Math.abs(Math.sin(a));
  const dip = neck === 'v' ? (spec.folded ? 74 : spec.id === 'henley' ? 65 : 133) * v : neck === 'scoop' ? 104 * fore : neck === 'square' ? 98 * Math.min(1, fore * 1.95) : (f ? 43 : 47) * fore;
  const h = neckTop(f) + (outer ? 13 : 0) + (neck === 'turtle' ? 48 : neck === 'mock' ? 28 : 0);
  const y = h - (tall ? fore * 13 : (b > 0 ? dip : -b * 14));
  const [, back, front] = torso(s, y);
  const reach = tall ? (f ? 19 : 34) + 10 * weight : front;
  const dz = neck === 'v' ? 7 : 5;
  const z = b > 0
    ? mix(f ? -47 : -53, reach + dz + (outer ? 21 : 0), Math.pow(b, low ? .64 : .93))
    : mix(f ? -47 : -53, back - dz - (outer ? 12 : 0), -b);
  return [r * round(Math.sin(a), neck === 'square' ? .58 : 1), y, z];
}

export function shirt(mesh, s, spec) {
  const { f, weight } = s;
  const { id, outer, ease, hem, open, rib, puff, neck } = spec;
  const strapless = neck === 'off';
  const tank = !spec.sleeveEnd && !outer && !strapless;
  const bottom = f ? 1307 : 1297, shoulder = f ? 1481 : 1540;
  const vest = outer && !spec.sleeveEnd;
  const start = vest ? (f ? 136 : 164) : f ? 190 : 220;
  const slit = open > 0;
  const span = N + (slit ? 1 : 0);
  const band = rib ? 51 : 19;
  const heights = [hem, hem + 4, hem + band - 3, hem + band, hem + band + 5,
    ...intervals(hem + band + 13, bottom, 30)];
  const base = heights.length - 1;
  for (let j = 1; j <= rows; j++) heights.push(mix(bottom, shoulder, j / rows));
  if (strapless) {
    const limit = (f ? 1409 : 1460) + (spec.sleeveEnd ? 10 : 0);
    heights.splice(base + 1, rows, limit - 57, limit - 28, limit - 19, limit - 14, limit - 4, limit);
  }
  if (tank) heights.length = base + 1;
  const last = heights.length - 1;
  const grid = [];
  for (let j = 0; j <= last; j++) {
    const h = heights[j];
    const dist = h - hem, t = ramp(bottom, shoulder, h);
    const [width, back, front] = torso(s, h);
    const relaxed = ramp(bottom, 1150, h);
    const room = outer ? ease + (rib ? 7 : 6) * relaxed : ease * (1 + relaxed * .34)
      + (rib ? 14 : 7) * relaxed * ramp(1000, 1160, h);
    const elastic = rib ? 11 * ramp(band + 29, band - 2, dist) : 0;
    const finishing = (dist === 0 || dist === band) ? -1.6 : 0;
    const drape = ramp(1120, 954, h) * (id === 'peplum_top' ? 63 : 2) + Math.max(0, 950 - h) * .085;
    const row = [];
    for (let i = 0; i < span; i++) {
      const col = Math.min(i, N - i);
      if (!strapless && j > base && j < last && col > armStart && col < armEnd) {
        row.push(-1); // The armhole is an opening, not a second layer of cloth.
        continue;
      }
      const side = i <= N / 2 ? 1 : -1;
      const cut = slit ? (.5 * open * 1000 + 1 + ramp(1230, shoulder, h) * 27) : 0;
      const a = tau * col / N + clamp(1 - col / armStart) * cut / width;
      const sine = Math.sin(a), cosine = Math.cos(a);
      const tail = Math.cos(a * 2) * ramp(hem + 110, hem, h) * (rib ? -2 : -7);
      const fold = (1 - t) * (2 + ramp(1190, 1000, h) * 3)
        * Math.sin(8 * a + .6 * Math.sin(h * .012)) * Math.sin(.008 * (dist + 23));
      const extra = room + finishing + drape - elastic + fold + (puff ? 7 * Math.cos(dist / 14) : 0);
      const x = (width + extra - (f && !outer ? 7 * ramp(1100, 1000, h) : 0)) * round(sine, .93);
      const extension = ramp(1040, 850, h);
      const z = mix(back - extra + (outer ? -7 : 10) * extension, front + extra + 34 * extension, .5 + .5 * round(cosine, .91 - .13 * extension));
      const [cx, cy, cz] = neckline(spec, s, a);
      // The centre drapes from the collar. The side edge rises to the shoulder.
      const sideT = ramp(0, N / 4, Math.min(col, N / 2 - col));
      const rise = clamp((h - bottom) / (shoulder - bottom));
      const neckY = cy - mix(34, 9, sideT);
      // A sleeveless edge follows the slope of the shoulder; a sleeve would hold it up.
      const summit = Math.min(neckY, shoulder + ease * .38 - (vest ? 26 * sideT : 0));
      const y = h + tail + rise * (summit - shoulder);
      let p = [x, y, z];
      if (strapless && j >= base) {
        p[1] = h - ramp(bottom, heights[last], h) * sine * sine * (f ? 50 : 66);
      } else if (j >= base) {
        const [w, b, d] = torso(s, y);
        const surface = mix(b - extra, d + extra + (outer ? 2 : 0), .5 + .5 * round(cosine, .86));
        const reach = mix(w + extra, start - 6 + weight * 5 + ease * .24, sideT * t);
        p[0] = reach * round(sine, .88);
        p[2] = surface;
      }
      if (tank) {
        // The side seam climbs towards the underarm.
        const join = ramp(bottom - 120, bottom, h);
        p[1] += (f ? 52 : 56) * join * sine * sine;
      }
      // Finish the bodice inside the waistband of a one-piece.
      if (spec.onePiece && h < 1195) {
        const taper = ramp(1195, 1150, h);
        p[0] *= 1 - .139 * taper;
        p[2] *= 1 - .187 * taper;
      }
      // Light jerseys sit close to the back. A deep shell here would leave
      // the back panel below the mattress in the sleeping pose.
      if (!outer && !rib && !f) {
        const backFit = ramp(1040, 1150, y) * ramp(1470, 1370, y) * ramp(-.38, -.91, cosine);
        p[2] += backFit * (13 + s.young * 4);
      }
      p[0] *= side;
      const binding = strapless ? heights[last] - h : Math.max(30, Math.hypot(cx - p[0] * side, cy - p[1], cz - p[2]));
      const armEdge = tank && j === base ? Math.max(0, Math.abs(col - 12) - 5) * 18 : 500;
      row.push(mesh.vertex(p, drapeBones(f, ...p), 0, dist, binding, slit ? col * width * tau / N : armEdge));
    }
    if (j) mesh.strip(grid[j - 1], row, {
      closed: !slit, skip: (i) => !strapless && j > base && Math.abs(Math.min(i + .5, N - i - .5) - N / 4) < 5,
    });
    grid.push(row);
  }
  if (s.young) keepOutside(mesh, s, grid.slice(0, base + 1).flat(), 6);
  if (strapless) wrapTorso(mesh, s, grid.filter((_, j) => heights[j] > 1200), 7, (y) => ramp(1200, 1290, y));
  if (tank) {
    singlet(mesh, s, spec, grid.filter((_, j) => heights[j] > 1225), { front: neckline(spec, s, 0)[1], back: neckline(spec, s, Math.PI)[1] });
    return;
  }
  let prev = grid[last];
  for (const d of strapless ? [] : [23, 18, 14, 4, 0]) {
    const row = [];
    for (let i = 0; i < span; i++) {
      const col = Math.min(i, N - i);
      const a = tau * col / N + (slit ? clamp(1 - col / armStart) * .64 : 0);
      const end = neckline(spec, s, a);
      if (i > N / 2) end[0] *= -1;
      const v = grid[last][i] * 3;
      const p = end.map((c, k) => mix(c, mesh.positions[v + k] * 1000, d / 33));
      if (d <= 14 && d > 0) {
        p[1] += 1.5;
        p[0] *= 1.011;
        p[2] += Math.cos(a) * 2;
      }
      row.push(mesh.vertex(p, torsoBones(f, ...p), 0, p[1] - hem, d && Math.max(d, Math.hypot(...p.map((c, k) => c - end[k]))), slit ? col * 15 : 500));
    }
    mesh.strip(prev, row, { closed: !slit });
    prev = row;
  }
  if (spec.folded) collar(mesh, s, grid, prev);
  if (spec.sleeveEnd) {
    for (const sign of [-1, 1]) {
      const rim = [];
      const add = (i, j) => rim.push(grid[j][sign > 0 ? i : N - i]);
      for (let i = armStart; i < armEnd; i++) add(i, base);
      for (let j = base; j < last; j++) add(armEnd, j);
      for (let i = armEnd; i > armStart; i--) add(i, last);
      for (let j = last; j > base; j--) add(armStart, j);
      sleeve(mesh, s, spec, rim, sign);
    }
  }
  if (!strapless) settleShoulders(mesh, s, spec, (x) => sample(f ? armB : armA, Math.max(x, f ? 180 : 220)));
}

// Turned points lie on the front panel. Sample the already fitted rows,
// including the shoulder slope, so the collar follows all three shape keys.
function collar(mesh, s, grid, neck) {
  const pos = (i) => mesh.positions.slice(i * 3, i * 3 + 3).map(v => 1000 * v);
  const last = grid.length - 1;
  for (const sign of [-1, 1]) {
    const index = (i) => sign > 0 ? i : (N - i) % N;
    let prev;
    for (const t of [0, .08, .27, .49, .72, .89, .95, 1]) {
      const row = [];
      for (let k = 0; k <= 6; k++) {
        const col = index(k);
        const first = pos(neck[col]);
        const length = sample([[0, .3], [1, 1.65], [2, 3.8], [3, 5], [4, 4], [6, .03]], k)[0];
        const at = length * t * .48;
        const j = Math.floor(at);
        const a = pos(grid[last - j][col]);
        const b = pos(grid[last - j - 1][col]);
        const p = a.map((v, i) => mix(first[i], mix(v, b[i], at - j), ramp(0, .31, t)));
        const puff = 5 + 6 * Math.sin(Math.PI * t);
        p[0] += sign * (puff * k / 8 + (k === 0 ? 2 : 0));
        p[1] += (1 - t) * 6;
        p[2] += puff;
        row.push(mesh.vertex(p, torsoBones(s.f, ...p), 5, (1 - t) * 90, 500, k * 18));
      }
      if (prev) mesh.strip(prev, row, { closed: false, reverse: sign > 0 });
      prev = row;
    }
  }
}
