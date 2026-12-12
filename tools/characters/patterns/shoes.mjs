import { intervals, mix, Pattern, ramp, round, sample, tau } from './mesh.mjs';

// Height, sole thickness, width allowance and construction. The two
// materials stay separate so the outsole can be recoloured independently.
const styles = {
  sneakers_high: [157, 26, 5, 'lace'],
  sneakers_low: [98, 24, 4, 'lace'],
  platform_sneakers: [111, 40, 6, 'lace'],
  running_shoes: [92, 23, 6, 'lace'],
  ankle_boots: [184, 20, 3, 'boot'],
  chelsea_boots: [174, 18, 3, 'boot'],
  hiking_boots: [159, 28, 8, 'boot'],
  work_boots: [183, 27, 8, 'boot'],
  snow_boots: [284, 28, 12, 'boot'],
  rain_boots: [348, 24, 6, 'boot'],
  knee_boots: [449, 19, 3, 'boot'],
  cowboy_boots: [330, 23, 5, 'boot'],
  ballet_flats: [61, 11, 0, 'flat'],
  court_shoes: [72, 16, 1, 'flat'],
  loafers: [69, 16, 2, 'loafer'],
  moccasins: [71, 13, 3, 'loafer'],
  espadrilles: [73, 21, 2, 'loafer'],
  oxfords: [87, 16, 2, 'lace'],
  slippers: [61, 20, 8, 'clog'],
  mules: [63, 18, 2, 'clog'],
  clogs: [78, 23, 6, 'clog'],
  slides: [62, 18, 4, 'straps'],
  flip_flops: [48, 12, 3, 'straps'],
  sandals: [103, 14, 3, 'straps'],
};

export function shoeSpec(id) {
  if (!styles[id]) return null;
  const [height, thickness, room, kind] = styles[id];
  return { id, height, thickness, room, kind };
}

export function insideShoe({ height, kind }, y, z) {
  if (y > height + 12) return false;
  if (kind === 'straps') return y < 4;
  if (kind === 'clog') return z > 7 || y < 5;
  if (kind === 'flat') return z > 64 || y < 18;
  if (kind === 'loafer') return z > 19 || y < 32;
  return z > 0 || y < height - 19;
}

function bones(side, y, z, f) {
  const name = side > 0 ? '_l' : '_r';
  const ball = ramp(5, 96, z) * .94;
  const calf = (1 - ball) * ramp(28, f ? 137 : 157, y);
  return { ['foot' + name]: 1 - ball - calf, ['ball' + name]: ball, ['calf' + name]: calf };
}

const N = 48;
function foot(shape, side, s, spec) {
  const { f, weight, young, slim } = s;
  const { height, thickness, room, id, kind } = spec;
  const top = thickness - 11;
  const athletic = kind === 'lace' || kind === 'boot';
  const base = (f ? 116 : 121) - 6 * (young + slim);
  const heel = f ? -144 : -152;
  const toe = (id === 'cowboy_boots' ? 164 : 145) + room;
  const end = shape.sole;
  const upper = shape.upper;
  const size = 4 * weight - 2 * slim - 3 * young;

  // Horizontal contours of the last. A narrower heel, wider ball, curved
  // toe and slight toe spring give one silhouette even when striding.
  function contour(mesh, y, rear, front, width, pad, lift = 0, edge = 500) {
    const row = [];
    for (let i = 0; i < N; i++) {
      const t = tau * i / N;
      const c = Math.cos(t);
      const z = mix(rear, front, 0.5 + 0.5 * round(c, .83));
      const spring = ramp(78, toe, z) * 9;
      const h = y + spring + lift * ramp(rear, front, z);
      const last = ramp(-55, 22, z);
      const roomy = ramp(100, 25, y);
      const axis = base + (f ? 7 : 10) * last;
      const fore = ramp(45, 122, z);
      const narrow = id === 'cowboy_boots' ? 12 : kind === 'flat' ? 6 : 1;
      const radius = width + pad + roomy * (last * 13 - fore * narrow);
      const lateral = radius * round(Math.sin(t), mix(.98, .60, roomy));
      const x = axis + lateral - 9 * fore;
      row.push(mesh.vertex([side * x, h, z], bones(side, h, z, f), 6, edge, z + 154, lateral));
    }
    return row;
  }

  const width = 46 + size + room + (kind === 'loafer' ? 5 : 0);
  let prev;
  for (const [rise, pad] of [[0, -2], [3, 2], [thickness - 4, 3], [thickness - 1, 2], [thickness, 0]]) {
    const row = contour(end, -11 + rise, heel - pad, toe + pad, width, pad, 0, thickness - rise);
    if (prev) end.strip(prev, row, { reverse: side < 0 });
    else cap(end, row, side < 0);
    prev = row;
  }
  cap(end, prev, side > 0);

  if (kind === 'straps') {
    // Each band has two finished side edges. V straps meet near the toe.
    if (id === 'flip_flops') strap(upper, side, s, base, size, 22, 16, 59, top);
    else if (id === 'slides') strap(upper, side, s, base, size, 14, 79, 7, top);
    else {
      strap(upper, side, s, base, size, 53, 32, 4, top);
      strap(upper, side, s, base, size, -25, 30, 13, top);
      const low = contour(upper, 63, heel, -7, 47 + size, 0, 0, 29);
      const high = contour(upper, 91, heel + 1, -8, 46 + size, 0, 0, 0);
      upper.strip(low, high, { reverse: side < 0 });
    }
    return;
  }

  prev = null;
  const ring = (...args) => {
    const row = contour(upper, ...args);
    if (prev) upper.strip(prev, row, { reverse: side < 0 });
    prev = row;
  };
  ring(top - 3, heel, toe, width, 0);
  ring(top + 6, heel, toe - 1, width, .5);
  const vamp = 43 + room + (thickness - 16) * .37;
  ring(vamp - 9, heel, toe - 6, width, 0);
  ring(vamp, heel + 1, toe - 18, width, -1.5);
  if (!athletic) {
    const opening = kind === 'flat' ? 55 : kind === 'clog' ? -11 : 15;
    ring(vamp + 6, heel, 99, width, -1, 2);
    ring(vamp + 11, heel + 4, opening + 14, width, -2, 3, 9);
    ring(vamp + 14, heel + 6, opening, width, -7, kind === 'flat' ? -1 : 7, 0);
    if (kind === 'clog') {
      // The back is open down to the sole. Lower the heel counter before
      // the instep and flare its edge outward.
      for (let i = upper.weights.length - N * 7; i < upper.weights.length; i++) {
        const z = upper.positions[3*i+2] * 1000;
        upper.positions[3*i+1] = mix(top + (i - upper.weights.length) * .007, upper.positions[3*i+1]*1000, ramp(-72,-8,z)) / 1000;
      }
    }
    return;
  }

  ring(vamp + 7, heel + 1, 94, width, -2, 1);
  ring(vamp + 11, heel + 2, 58, width, -2, 5);
  const tall = height > 120;
  const neck = tall ? 97 : height;
  const padded = id !== 'oxfords';
  ring(65, heel + 1, 25, width, -2, 6, height - 66);
  ring(neck - 9, heel + 2, 1, width, padded ? 1 : -2, 8, height - neck + 9);
  ring(neck, heel + 5, -9, width, -2, 8, height - neck);
  if (!tall) {
    ring(neck - 2, heel + 9, -15, width, -6, 8, 0);
    return;
  }
  // The calf axis continues the leg pattern above the ankle.
  const cuff = id === 'snow_boots' ? 43 : id === 'cowboy_boots' ? 21 : 15;
  const heights = [...intervals(112, height-cuff-6, 24),height-cuff,height-cuff+4,height-5,height,height-2];
  for (let j = 0; j < heights.length; j++) {
    const y = heights[j];
    const [axis, z, rx, rz] = sample(f ? shaftB : shaftA, y);
    const lip = j === heights.length-1 ? -5 : y > height-cuff ? 4 : 0;
    const allowance = 8 + room + lip + size + 8*weight*ramp(135,305,y) + (id === 'snow_boots' ? 10 : 0);
    const row = [];
    for (let i = 0; i < N; i++) {
      const t = tau*i/N;
      const dip = id === 'cowboy_boots' ? 24 * Math.abs(Math.cos(t))*ramp(235,height,y) : 0;
      const lateral = (rx+allowance)*Math.sin(t);
      const x = axis + lateral - (slim+young)*5;
      const depth = z + (rz+allowance)*Math.cos(t);
      row.push(upper.vertex([side*x,y-dip,depth], bones(side,y,depth,f),6,height-y,depth+154,lateral));
    }
    upper.strip(prev, row, { reverse: side<0 });
    prev = row;
  }
}

const shaftA = [[110,120,-78,39,55],[170,125,-85,38,47],[245,126,-86,43,54],
  [320,127,-83,59,68],[397,125,-78,67,78],[460,125,-68,63,75]];
const shaftB = [[110,116,-81,36,49],[160,116,-87,35,46],[240,117,-89,46,54],
  [320,119,-91,61,64],[370,119,-90,65,73],[460,114,-75,59,71]];

function cap(mesh, row, reverse) {
  // A fan anchored on the perimeter would span multiple flex joints.
  // Bridge across the width of the sole at each longitudinal station.
  const a = row.slice(0, N/2+1);
  const b = [row[0], ...row.slice(N/2).reverse()];
  for (let i = 0; i < N/2; i++) {
    const tris = [[a[i],b[i],b[i+1]], [a[i],b[i+1],a[i+1]]];
    for (const face of tris) if (new Set(face).size === 3) mesh.indices.push(...(reverse ? face.reverse() : face));
  }
}

function strap(mesh, side, s, axis, size, centre, width, peak, top) {
  let prev;
  for (const d of [-.5,-.41,.41,.5]) {
    const row = [];
    for (let j = 0; j <= 24; j++) {
      const t = Math.PI*(j/24-.5);
      const z = centre + width*d + peak * Math.cos(t);
      const widthHere = 54 + size + 12*ramp(-44,28,z);
      const rise = mix(81,43,ramp(-42,105,z)) + (s.f ? -2 : 4);
      const y = top - 4 + rise*round(Math.cos(t),.71);
      const lateral = widthHere*Math.sin(t);
      row.push(mesh.vertex([side*(axis+7+lateral), y, z], bones(side,y,z,s.f),6,(.5-Math.abs(d))*width,z+154,lateral));
    }
    if (prev) mesh.strip(prev,row,{closed:false,reverse:side>0});
    prev = row;
  }
}

export function shoes(s, spec) {
  const pair = { upper: new Pattern(), sole: new Pattern() };
  for (const side of [-1, 1]) foot(pair, side, s, spec);
  return pair;
}
