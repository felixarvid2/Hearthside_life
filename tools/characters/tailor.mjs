// Rebuild the capsule collection with: node tools/characters/tailor.mjs
// Each block is a shipped CC0 shell. Keep UVs, weights and every shape key,
// applying the cut to both endpoints of each relative morph. Measurements in m.
import { NodeIO } from '@gltf-transform/core';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

process.chdir(fileURLToPath(new URL('../..', import.meta.url)));
const root = 'public/assets/characters/modular/';
const manifest = JSON.parse(fs.readFileSync(root + 'manifest.json'));
const collection = [
  ['sunset_tee', 'Sunset box tee', 'tee_elbow', '#245963', 'box'],
  ['league_jersey', 'League jersey', 'rugby_top', '#993e41', 'jersey'],
  ['cloud_knit', 'Cloud pullover', 'sweatshirt', '#6980a2', 'balloon'],
  ['sailor_blouse', 'Sailor blouse', 'blouse_long', '#354364', 'bell'],
  ['trail_cargos', 'Trail cargos', 'jeans_straight', '#647353', 'cargo'],
  ['pleated_skirt', 'Pleated skirt', 'skirt_aline', '#854759', 'pleat'],
  ['citrus_dress', 'Citrus dress', 'dress_aline', '#388677', 'swing'],
  ['star_pyjamas', 'Star pyjamas', 'tracksuit', '#534883', 'cuffs'],
  ['college_jacket', 'College jacket', 'bomber', '#28584e', 'varsity'],
  ['quilt_vest', 'Quilted vest', 'puffer_vest', '#bb633b', 'quilt'],
];
const io = new NodeIO();
const ramp = (a, b, x) => Math.min(1, Math.max(0, (x - a) / (b - a)));
function shape(cut, [x, y, z], female) {
  const h = y * (female ? 1.04 : 1), w = Math.abs(x) * (female ? 1.12 : 1);
  const waist = ramp(1.43, 1.10, h);
  const arm = ramp(0.25, 0.41, w);
  const cuff = ramp(0.72, 0.58, w);
  let expand = 0, sleeve = 0, leg = 0;
  switch (cut) {
    case 'box': expand = waist * 0.105; sleeve = arm * 0.18; break;
    case 'jersey': expand = waist * 0.14; sleeve = arm * 0.075 * cuff; y -= 0.027 * waist; break;
    case 'balloon': expand = waist * 0.19; sleeve = arm * 0.26 * cuff; break;
    case 'bell': sleeve = arm * ramp(0.42, 0.69, w) * 0.81; expand = waist * 0.12; break;
    case 'varsity': sleeve = arm * 0.16 * cuff; expand = waist * 0.16; y -= 0.048 * waist; break;
    case 'quilt': expand = 0.16 + 0.024 * Math.cos(h * 61); y -= 0.064 * waist; break;
    case 'cargo': leg = 0.32 * ramp(0.95, 0.69, h) * ramp(0.11, 0.26, h); break;
    case 'cuffs':
      leg = 0.20 * ramp(0.94, 0.66, h) * ramp(0.11, 0.22, h);
      sleeve = arm * 0.18 * cuff; break;
    case 'pleat':
    case 'swing': {
      const t = ramp(1.09, 0.60, h);
      const angle = Math.atan2(x, z + 0.047);
      expand = t * (cut === 'pleat' ? 0.08 + 0.064 * Math.cos(angle * 16) : 0.21 + 0.047 * Math.cos(angle * 9));
      y -= (cut === 'pleat' ? 0.075 : 0.096) * t;
    }
  }
  x += x * expand + (x - Math.sign(x) * 0.125) * leg;
  y += (y - (female ? 1.389 : 1.435)) * sleeve;
  z += (z + 0.045) * (expand + leg + sleeve);
  return [x, y, z];
}

for (const [id, label, block, color, cut] of collection) {
  const g = structuredClone(manifest.garments.find((g) => g.id === block));
  const main = g.colorRegions[0];
  Object.assign(g, { id, label, source: 'tools/characters/tailor.mjs', thumbnail: 'thumbs/' + id + '.webp' });
  main.default = color;
  main.palette = [color, '#d8934a', '#a44656', '#2c6967', '#405180', '#674676', '#eee1c8', '#39353d'];
  for (const body of manifest.bodies.filter((b) => !b.base)) {
    const doc = await io.read(root + g.files[body.id]);
    const fit = (p) => shape(cut, p, body.frame === 'b');
    for (const mesh of doc.getRoot().listMeshes()) {
      mesh.setName('Garment_' + id);
      for (const primitive of mesh.listPrimitives()) {
        const pos = primitive.getAttribute('POSITION');
        const deltas = primitive.listTargets().map((t) => t.getAttribute('POSITION')).filter(Boolean);
        for (let i = 0; i < pos.getCount(); i++) {
          const p = pos.getElement(i, []), q = fit(p);
          for (const delta of deltas) {
            const end = fit(delta.getElement(i, []).map((v, j) => p[j] + v));
            delta.setElement(i, end.map((v, j) => v - q[j]));
          }
          pos.setElement(i, q);
        }
      }
    }
    const stem = 'garments/' + id + '__' + body.id;
    await io.write(root + stem + '.glb', doc);
    execFileSync(process.execPath, ['tools/characters/cover-masks.mjs', root + body.file, root + stem + '.glb',
      root + stem + '.cover.json', '--body', body.id, '--garment', id]);
    for (const other of manifest.bodies.filter((b) => (b.base ?? b.id) === body.id)) {
      g.files[other.id] = stem + '.glb';
      g.covers[other.id] = stem + '.cover.json';
    }
  }
  const i = manifest.garments.findIndex((part) => part.id === id);
  if (i < 0) manifest.garments.push(g);
  else manifest.garments[i] = g;
}
fs.writeFileSync(root + 'manifest.json', JSON.stringify(manifest, null, 1) + '\n');
console.log('Regenerate thumbnails with --part ' + collection.map(([id]) => id).join(','));
