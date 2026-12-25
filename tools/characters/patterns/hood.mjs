import { mix, ramp, tau, torsoBones } from './mesh.mjs';
import { neckTop } from './shirt.mjs';

// A rolled hood is a padded loop draped on the shoulders. Its centre falls
// down the back and the two ends disappear under the drawstring eyelets.
export function hood(mesh, s, up) {
  const { f, weight } = s;
  const h = neckTop(f) - 6;
  const radius = (f ? 98 : 114) + 10 * weight;
  let prev;
  for (let i = 0; i <= 42; i++) {
    const a = i / 42 * tau;
    const c = Math.cos(a), back = Math.max(0, -c);
    const thick = (32 - 24 * Math.max(0, c) ** 3) * (up ? 0.8 : 1);
    const row = [];
    for (let k = 0; k < 12; k++) {
      const t = k / 12 * tau;
      const r = radius + thick * Math.cos(t);
      const p = [
        Math.sin(a) * r,
        h + 18 - 62 * Math.max(0, c) - 78 * back * back + thick * Math.sin(t),
        -47 + c * (r + 24 + 16 * back),
      ];
      row.push(mesh.vertex(p, torsoBones(f, ...p), 4, 400, 500, 500));
    }
    if (prev) mesh.strip(prev, row, { reverse: true });
    prev = row;
  }
  if (!up) return;
  // Head-driven crown with a neck-driven lower edge.
  const crown = f ? 1798 : 1841;
  prev = null;
  for (const [d, w, gap] of [[333, 119, .41], [286, 130, .72], [234, 133, .97], [161, 130, 1],
    [112, 121, .81], [75, 110, .51], [51, 96, .08], [39, 86, 0], [17, 58, 0], [4, 30, 0], [0, .1, 0]]) {
    const row = [];
    for (let i = 0; i <= 40; i++) {
      const a = mix(gap, tau - gap, i / 40);
      const b = (i === 1 || i === 39) && gap > 0 ? 5 : 0;
      const p = [Math.sin(a) * (w + b), crown - d - 44 * Math.cos(a) * ramp(200, 320, d),
        -13 + Math.cos(a) * (w * 1.18 + b)];
      const head = ramp(320, 218, d);
      row.push(mesh.vertex(p, { Head: head, neck_01: (1 - head) * .68, spine_03: (1 - head) * .32 },
        4, 400, gap > 0 ? Math.min(i, 40 - i) * 14 : 500));
    }
    if (prev) mesh.strip(prev, row, { closed: false });
    prev = row;
  }
}
