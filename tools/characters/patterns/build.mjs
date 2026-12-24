// From the repository root: node tools/characters/patterns/build.mjs [garment ids...]
// Keep the original rig and materials. The new cuts are generated offline,
// so each item uses the usual GLB loader and shares geometry across people.
import fs from 'node:fs';
import { NodeIO } from '@gltf-transform/core';
import { Pattern, ramp, writePanels } from './mesh.mjs';
import { trousers, trouserSpec } from './trousers.mjs';
import { skirt, skirtSpec } from './skirt.mjs';
import { setDye } from './dyes.mjs';
import { shoes, shoeSpec, insideShoe } from './shoes.mjs';
import { accessories, accessory } from './extras.mjs';
import { Skin } from './fitted.mjs';
import { hood } from './hood.mjs';
import { neckTop, shirt, shirtSpec } from './shirt.mjs';

const root = 'public/assets/characters/modular/';
const manifest = JSON.parse(fs.readFileSync(root + 'manifest.json'));
const io = new NodeIO();
const variants = {
  sunset_tee: 'tee_elbow', league_jersey: 'rugby_top', cloud_knit: 'sweatshirt', sailor_blouse: 'blouse_long',
  trail_cargos: 'jeans_straight', pleated_skirt: 'skirt_aline', citrus_dress: 'dress_aline',
  star_pyjamas: 'tracksuit', college_jacket: 'bomber', quilt_vest: 'puffer_vest',
};

function draft(g, spec, s) {
  const mesh = new Pattern();
  if (spec.skirt) skirt(mesh, s, spec.skirt);
  if (spec.pants) trousers(mesh, s, spec.pants);
  if (spec.top) shirt(mesh, s, spec.top);
  if (spec.top?.hood) hood(mesh, s, g.id === 'hoodie_up');
  return mesh;
}

// Leave a little skin inside each opening. The rest can be hidden even
// beneath roomy clothes for which a short normal ray wouldn't hit the cloth.
function covered(spec, f, region, x, y, z) {
  const { top, pants, skirt, shoe } = spec;
  if (shoe) return (region.startsWith('foot') || region.startsWith('calf')) && insideShoe(shoe, y, z);
  if (skirt && y > skirt.hem + 72 && y < skirt.waist - 20 &&
    (region === 'hips' || region === 'belly' || region.startsWith('thigh') || region.startsWith('calf'))) return true;
  if (pants && y > pants.hem + (pants.hem > 740 ? 3 : 16) && y < pants.waist - 20 &&
    (region === 'hips' || region === 'belly' || region.startsWith('thigh') || region.startsWith('calf'))) return true;
  if (top) {
    if (region.startsWith('upperarm') || region.startsWith('forearm')) {
      if (top.neck === 'off' && x < (f ? 220 : 264)) return false;
      return x < top.sleeveEnd - 19;
    }
    if (region !== 'chest' && region !== 'belly' && region !== 'hips') return false;
    if (top.open && z > 0 && x < top.open * 500 + 40 + 58 * ramp(1240, 1470, y)) return false;
    const low = top.hem + (top.onePiece ? -12 : 20);
    // A close singlet needs no hidden skin near its edges.
    if (!top.sleeveEnd && !top.outer && top.neck !== 'off') return y > low && y < (f ? 1290 : 1280);
    const inset = top.neck === 'off' ? 197 : top.neck === 'v' || top.neck === 'scoop' || top.neck === 'square' ? 155 : 69;
    const collar = neckTop(f) - 15 - (z > -25 ? inset : 40);
    if (top.neck === 'off') return y > low && y < (f ? 1370 : 1385);
    // Beyond the widest neckline the shoulder is always under the cloth.
    if (top.sleeveEnd && x > (f ? 100 : 116) && y > low) return true;
    const edge = top.sleeveEnd ? 145 : 94;
    if (!top.sleeveEnd && y > low && y < (f ? 1312 : 1335) && z > (f ? -12 : 66) && x > 64) return true;
    return y > low && y < collar + 38 * ramp(65, edge, x)
      && (top.sleeveEnd || y < 1285 || x < edge);
  }
  return false;
}

function coverMask(skin, g, spec, body, f) {
  const mask = { v: 1, body: body.id, garment: g.id, coverDist: .06, meshes: {}, vertexCounts: {} };
  for (const n of skin.listNodes()) {
    if (!n.getName().startsWith('Body_') || !n.getMesh()) continue;
    const region = n.getName().slice(5);
    n.getMesh().listPrimitives().forEach((prim, index) => {
      const key = n.getName() + '/' + index;
      const pos = prim.getAttribute('POSITION');
      const buf = Buffer.alloc(Math.ceil(pos.getCount() / 8));
      mask.vertexCounts[key] = pos.getCount();
      for (let i = 0; i < pos.getCount(); i++) {
        const [x, y, z] = pos.getElement(i, []);
        if (covered(spec, f, region, Math.abs(x) * 1000, y * 1000, z * 1000)) buf[i >> 3] |= 1 << (i & 7);
      }
      if (buf.some(Boolean)) mask.meshes[key] = buf.toString('base64');
    });
  }
  return mask;
}

const requested = process.argv.slice(2);
for (const body of manifest.bodies.filter(b => !b.base)) {
  const f = body.frame === 'b';
  const skin = (await io.read(root + body.file)).getRoot();
  const shapes = ['base', 'weight', 'young', 'slim'].map((key) => {
    const s = { f, weight: 0, young: 0, slim: 0, [key]: 1 };
    return { ...s, skin: new Skin(skin, s) };
  });
  for (const g of manifest.garments) {
    if (requested.length && !requested.includes(g.id) && !requested.includes(g.slot)) continue;
    const pants = g.slot === 'bottom' || g.slot === 'full' ? trouserSpec(g.id) : null;
    const skirt = skirtSpec(g.id);
    const shoe = shoeSpec(g.id);
    const extra = accessories.has(g.id);
    if (!['top', 'outer'].includes(g.slot) && !pants && !skirt && !shoe && !extra) continue;
    setDye(g);
    const src = variants[g.id] ?? g.id;
    const { finish } = extra ? {} : JSON.parse(fs.readFileSync('authoring/characters/garments/' + src + '/params.json'));
    const spec = { pants, skirt, shoe, top: g.slot === 'bottom' || shoe || extra ? null : shirtSpec(g, finish.cut ?? {}, f) };
    const file = root + g.files[body.id];
    const doc = await io.read(file);
    const mesh = doc.getRoot().listMeshes()[0];
    mesh.setName('Garment_' + g.id);
    const getMaterial = id => {
      const region = g.colorRegions.find(r => r.id === id);
      return doc.getRoot().listMaterials().find(m => region?.materials.includes(m.getName()));
    };
    const material = getMaterial('main') ?? mesh.listPrimitives()[0].getMaterial();
    for (const prim of mesh.listPrimitives()) {
      for (const target of prim.listTargets()) target.dispose();
      prim.dispose();
    }
    const binds = new Set(doc.getRoot().listSkins().map(s => s.getInverseBindMatrices()));
    for (const attr of doc.getRoot().listAccessors()) if (!binds.has(attr)) attr.dispose();
    if (extra) {
      const parts = shapes.map(s => accessory(s,g.id));
      writePanels(doc, mesh, parts.map(p => p.main), material);
      if (getMaterial('detail')) writePanels(doc, mesh, parts.map(p => p.detail), getMaterial('detail'));
      g.followsMorphs = ['weight', 'young', 'build2'];
    } else if (shoe) {
      const pairs = shapes.map(s => shoes(s, shoe));
      writePanels(doc, mesh, pairs.map(pair => pair.upper), material);
      writePanels(doc, mesh, pairs.map(pair => pair.sole), getMaterial('sole'));
    } else writePanels(doc, mesh, shapes.map(s => draft(g, spec, s)), material);
    await io.write(file, doc);
    if (!extra) fs.writeFileSync(root + g.covers[body.id], JSON.stringify(coverMask(skin, g, spec, body, f)) + '\n');
    console.log(body.id, g.id, mesh.listPrimitives().reduce((n, p) => n + p.getIndices().getCount() / 3, 0));
  }
}
fs.writeFileSync(root + 'manifest.json', JSON.stringify(manifest, null, 1) + '\n');
