import { describe, expect, it } from 'vitest';
import { MeshStandardMaterial, Vector2 } from 'three';
import { tailor } from '../../../../src/characters/modular/fabric';
import { catalogue, fabricFor } from '../../../../src/characters/modular/textiles';
import { realManifest } from './helpers';

describe('garment materials', () => {
  it('assigns exactly one material to every shipped piece', () => {
    const ids = Object.values(catalogue).flatMap((group) => group.split(/\s+/));
    expect(ids.sort()).toEqual(realManifest().garments.map((g) => g.id).sort());
  });

  it('distinguishes finishes and leaves the separate shoe sole untouched', () => {
    const m = realManifest();
    const g = m.garments.find((x) => x.id === 'sneakers_high')!;
    const finish = (region: string) => {
      const material = new MeshStandardMaterial();
      material.name = g.colorRegions.find((r) => r.id === region)!.materials[0]!;
      tailor(material, g, m.bodies[0]!, { value: 0 }, new Vector2());
      return material.roughness;
    };
    expect(finish('main')).toBe(fabricFor(g.id).roughness);
    expect(finish('sole')).toBe(1);
    expect(fabricFor('sweater_v').roughness).toBeGreaterThan(fabricFor('gown').roughness);
    expect(fabricFor('jeans_slim').weave).toBe('denim');
  });
});
