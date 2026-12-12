import { existsSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { ModularCharacter } from '../../../../src/characters/modular/ModularCharacter';
import { prints } from '../../../../src/characters/modular/prints';
import type { CoverMaskFile } from '../../../../src/characters/modular/types';
import { look, realManifest, repo, testCache } from './helpers';

const manifest = realManifest();
const asset = (file: string) => repo('public/assets/characters/modular/' + file);

describe('tailored garments', () => {
  it.each(manifest.bodies.map((b) => b.id))('loads every cut with its fitted mesh and cover mask on %s', async (bodyId) => {
    const masks: Record<string, CoverMaskFile> = {};
    const character = new ModularCharacter(testCache(masks), manifest, []);
    try {
      for (const id of Object.keys(prints)) {
        const g = manifest.garments.find((g) => g.id === id)!;
        expect(g.files[bodyId]).toContain('/' + id + '__');
        expect(existsSync(asset(g.thumbnail!))).toBe(true);
        const file = g.covers![bodyId]!;
        masks[file] = JSON.parse(readFileSync(asset(file), 'utf8')) as CoverMaskFile;
        expect(masks[file].garment).toBe(id);
        const outfit = { [g.slot]: id };
        await character.apply(look({ bodyId, outfits: { everyday: outfit } }), 'everyday', 'child');
        expect(character.issues, id).toEqual([]);
        expect(character.equipped().garments).toEqual(outfit);
      }
    } finally { character.dispose(); }
  });
});
