import { readFileSync } from 'node:fs';
import { BufferAttribute, SkinnedMesh, Vector3, Vector4 } from 'three';
import { describe, expect, it } from 'vitest';
import { ModularCharacter } from '../../../../src/characters/modular/ModularCharacter';
import type { CoverMaskFile, ModularOutfit } from '../../../../src/characters/modular/types';
import { look, parseGlb, realManifest, repo, testCache } from './helpers';

const manifest = realManifest();
const asset = (file: string) => repo('public/assets/characters/modular/' + file);
const fitted = ['scarf', 'tie', 'bow_tie', 'belt_wide', 'belt_leather', 'backpack', 'crossbody_bag', 'fanny_pack'];
const garments = manifest.garments.filter(g => ['top', 'full', 'bottom', 'outer', 'shoes'].includes(g.slot) || fitted.includes(g.id));

function validMesh(mesh: SkinnedMesh, file: string) {
  const geo = mesh.geometry;
  const pos = geo.getAttribute('position');
  const normal = geo.getAttribute('normal');
  const seam = geo.getAttribute('_seam');
  const weights = geo.getAttribute('skinWeight');
  const joints = geo.getAttribute('skinIndex');
  expect(seam.itemSize, file).toBe(4);
  expect(mesh.morphTargetDictionary, file).toMatchObject({ weight: 0, young: 1, build2: 2 });   // neckwear may follow face2 too
  for (const attr of [pos, normal, weights, joints, seam,
    ...geo.morphAttributes.position!, ...geo.morphAttributes.normal!]) {
    expect(attr.count, file).toBe(pos.count);
    if (attr instanceof BufferAttribute) expect(attr.array.every(Number.isFinite), file).toBe(true);
  }

  const n = new Vector3();
  for (let i = 0; i < pos.count; i++) {
    const sum = weights.getX(i) + weights.getY(i) + weights.getZ(i) + weights.getW(i);
    const max = Math.max(joints.getX(i), joints.getY(i), joints.getZ(i), joints.getW(i));
    if (max >= mesh.skeleton.bones.length || Math.abs(sum - 1) > 1e-5) throw Error(file + ' unbound vertex ' + i);
    if (Math.abs(n.fromBufferAttribute(normal, i).lengthSq() - 1) > 0.001) throw Error(file + ' bad normal ' + i);
  }

  const index = geo.getIndex()!;
  const a = new Vector3(), b = new Vector3(), c = new Vector3();
  for (let i = 0; i < index.count; i += 3) {
    a.fromBufferAttribute(pos, index.getX(i));
    b.fromBufferAttribute(pos, index.getX(i + 1));
    c.fromBufferAttribute(pos, index.getX(i + 2));
    if (!(b.sub(a).cross(c.sub(a)).lengthSq() > 1e-20)) throw Error(file + ' invalid triangle ' + i / 3);
  }
}

describe('fitted wardrobe', () => {
  it.each(manifest.bodies.filter(b => !b.base).map(b => b.id))('has valid panels and skin masks on %s', async body => {
    for (const g of garments) {
      const file = g.files[body]!;
      const { scene } = await parseGlb(asset(file));
      const materials = new Set<string>();
      scene.traverse(m => {
        if (!(m instanceof SkinnedMesh)) return;
        validMesh(m, file);
        for (const mat of Array.isArray(m.material) ? m.material : [m.material]) materials.add(mat.name);
      });
      for (const region of g.colorRegions) {
        expect(region.materials.some(name => materials.has(name)), file).toBe(true);
      }
      if (fitted.includes(g.id)) continue;
      const mask = JSON.parse(readFileSync(asset(g.covers![body]!), 'utf8')) as CoverMaskFile;
      expect([mask.garment, mask.body]).toEqual([g.id, body]);
      for (const [region, data] of Object.entries(mask.meshes)) {
        expect(Buffer.from(data, 'base64').length, file).toBe(Math.ceil(mask.vertexCounts[region]! / 8));
      }
    }
  }, 30_000);

  it('updates the same shirt when a vest, sleeves, high waist or boots are swapped', async () => {
    const cache = testCache();
    const character = new ModularCharacter(cache, manifest, []);
    const change = (outfit: ModularOutfit) =>
      character.apply(look({ outfits: { everyday: { top: 'tshirt_crew', ...outfit } } }));
    try {
      await change({ bottom: 'jeans_straight', shoes: 'sneakers_low' });
      const mesh = character.root.getObjectByName('part:tshirt_crew')!.children[0] as SkinnedMesh;
      const material = Array.isArray(mesh.material) ? mesh.material[0]! : mesh.material;
      const shader = { uniforms: {} as Record<string, { value: Vector4 }>, vertexShader: '', fragmentShader: '' };
      material.onBeforeCompile(shader as never, null as never);
      const fit = shader.uniforms.uFit!.value;
      expect(fit.x).toBe(0);
      expect(fit.w).toBe(2);                                    // 2: a top is worn, 1: tucked in
      expect(fit.z).toBeLessThan(0.125);
      await change({ outer: 'puffer_vest', bottom: 'skirt_aline', shoes: 'knee_boots' });
      expect(fit.x).toBe(1);
      expect(fit.y).toBeGreaterThan(1.12);
      expect(fit.z).toBeGreaterThan(0.4);
      expect(fit.w).toBe(3);
      await change({ outer: 'parka' });
      expect(fit.toArray()).toEqual([2, 0, 0, 2]);
      await change({});
      expect(fit.toArray()).toEqual([0, 0, 0, 2]);
    } finally { character.dispose(); cache.dispose(); }
  });
});
