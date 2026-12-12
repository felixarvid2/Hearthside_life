// The serializable look of a modular character: migration of stored data, derivation for people who have none yet
// (nothing is written back implicitly), sanitizing against the manifest, and the outfit of a category. Pure functions.

import type { Appearance, Hex, LifeStage, OutfitCategory } from '../../core/types';
import { OUTFIT_CATEGORIES } from '../../core/types';
import type { ContentDB } from '../../content/types';
import { findBody, findFacialHair, findGarment, findHair, presetsFor } from './manifest';
import { underwearStyle } from './underwear';
import { conflicts } from './restrictions';
import { applyStageRules, defaultHairFor, defaultOutfitFor, partAllowedForStage } from './stageRules';
import { MODULAR_LOOK_VERSION, MODULAR_SLOTS } from './types';
import type { ModularLook, ModularManifest, ModularOutfit, ModularSlot } from './types';

const isRec = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);
const isHex = (v: unknown): v is Hex => typeof v === 'string' && /^#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/.test(v);

/** Slot order used when resolving conflicts: a one-piece wins over top and bottom, then inner to outer. */
const SLOT_PRIORITY: readonly ModularSlot[] = ['full', 'top', 'bottom', 'outer', 'shoes', 'hat', 'eyewear', 'earrings', 'neck', 'wrist', 'waist', 'bag'];

/**
 * Reads a stored look (any version this build knows). Version 2 is current; version 1 (no facial hair) is migrated by
 * adding `facialHairId: null`. Returns a clean copy, or null when the data
 * cannot be understood (wrong shape, missing body or colors, unknown future version).
 */
export function migrateModularLook(raw: unknown): ModularLook | null {
  let v = raw;
  if (typeof v === 'string') { try { v = JSON.parse(v); } catch { return null; } }
  if (!isRec(v) || typeof v.v !== 'number') return null;
  if (v.v === 1) return readLook(v, 1);
  if (v.v === 2) return readLook(v, 2);
  return null;
}

/** Shared reader of v1 and v2 (v1 had no `facialHairId`); the result is always the current version. */
function readLook(r: Record<string, unknown>, version: 1 | 2): ModularLook | null {
  if (typeof r.bodyId !== 'string' || !r.bodyId) return null;
  if (r.hairId !== null && r.hairId !== undefined && typeof r.hairId !== 'string') return null;
  if (version === 2 && r.facialHairId !== null && r.facialHairId !== undefined && typeof r.facialHairId !== 'string') return null;
  const c = r.colors;
  if (!isRec(c) || !isHex(c.skin) || !isHex(c.eyes) || !isHex(c.hair)) return null;
  const garments: Record<string, Record<string, Hex>> = {};
  if (c.garments !== undefined) {
    if (!isRec(c.garments)) return null;
    for (const [gid, regs] of Object.entries(c.garments)) {
      if (!isRec(regs)) return null;
      const row: Record<string, Hex> = {};
      for (const [rid, hex] of Object.entries(regs)) { if (!isHex(hex)) return null; row[rid] = hex; }
      garments[gid] = row;
    }
  }
  const outfits: ModularLook['outfits'] = {};
  if (r.outfits !== undefined) {
    if (!isRec(r.outfits)) return null;
    for (const cat of OUTFIT_CATEGORIES) {
      const o = r.outfits[cat];
      if (o === undefined) continue;
      if (!isRec(o)) return null;
      const row: ModularOutfit = {};
      for (const slot of MODULAR_SLOTS) {
        const id = o[slot];
        if (id === undefined || id === null) continue;
        if (typeof id !== 'string') return null;
        row[slot] = id;
      }
      outfits[cat] = row;
    }
  }
  const morphs: Record<string, number> = {};
  if (r.morphs !== undefined) {
    if (!isRec(r.morphs)) return null;
    for (const [k, n] of Object.entries(r.morphs)) { if (typeof n !== 'number' || !Number.isFinite(n)) return null; morphs[k] = n; }
  }
  const out: ModularLook = { v: MODULAR_LOOK_VERSION, bodyId: r.bodyId, hairId: (r.hairId as string | null | undefined) ?? null, facialHairId: version === 2 ? ((r.facialHairId as string | null | undefined) ?? null) : null, outfits, colors: { skin: c.skin, eyes: c.eyes, hair: c.hair, garments }, morphs };
  if (isRec(r.underwear) && isHex(r.underwear.color)) {
    const style = underwearStyle(r.underwear.id);
    if (style) out.underwear = { id: style.id, color: r.underwear.color };
  }
  if (typeof r.seed === 'number' && Number.isFinite(r.seed)) out.seed = r.seed;
  return out;
}

// Use the closest fitted cut when a classic look first appears in the modular style.
// Matching ids (e.g. bob-chin -> bob_chin) need no entry here.
const classicCuts = new Map(Object.entries({
  buzz: 'buzz_cut', 'crop-side-part': 'side_part_short', 'curly-top': 'curly_medium',
  'waves-shoulder': 'wavy_medium', 'bun-top': 'top_bun', 'afro-coily': 'afro_short',
  'braids-twin': 'braids_two', 'fade-crop': 'crew_cut', quiff: 'short_textured',
  'curly-crop': 'curly_short', 'locs-medium': 'dreads_short', 'waves-long': 'long_wavy',
  'bun-messy': 'messy_bun', 'layered-shoulder': 'layered_medium', 'afro-puffs': 'space_buns',
  'man-bun': 'top_knot', pompadour: 'side_swept', 'twin-tails': 'pigtails',
}));

/** Derive a look without modifying the save. Only use parts fitted to this body and life stage. */
export function deriveModularLook(appearance: Appearance, manifest: ModularManifest, _content?: ContentDB, stage?: LifeStage): ModularLook {
  const bodyId = manifest.defaults.bodyByFrame[appearance.frame];
  // Use classic style identifiers for a stable wardrobe across portraits, the
  // creator and the world. Recolouring never rerolls clothes or advances the RNG.
  const options = stage && appearance.hair.styleId
    ? presetsFor(manifest, bodyId, stage).filter((p) => p.stages)
    : [];
  const key = [appearance.hair.styleId, appearance.face?.presetId, appearance.bodyPresetId].join('|');
  let hash = 2166136261;
  for (let i = 0; i < key.length; i++) hash = Math.imul(hash ^ key.charCodeAt(i), 16777619);
  const preset = options.length ? options[(hash >>> 0) % options.length] : undefined;
  const outfit = preset ? { ...preset.outfit } : defaultOutfitFor(manifest, bodyId, stage);
  const { styleId, facialHairId } = appearance.hair;
  const cut = classicCuts.get(styleId) ?? styleId?.replaceAll('-', '_');
  const hair = cut && partAllowedForStage('hair', cut, stage) ? findHair(manifest, cut) : undefined;
  const beard = facialHairId && partAllowedForStage('facial', facialHairId, stage)
    ? findFacialHair(manifest, facialHairId.replaceAll('-', '_')) : undefined;
  const params = appearance.face?.params;
  const values: Record<string, number | undefined> = {
    nose_width: params?.noseWidth, mouth_width: params?.mouthWidth, jaw_width: params?.jawWidth,
    chin_length: params?.chin, weight: appearance.body?.build,
  };
  const morphs: Record<string, number> = {};
  for (const { id, range, group } of findBody(manifest, bodyId)?.morphs ?? []) {
    const value = values[id];
    if (group !== 'stage' && value && Number.isFinite(value)) morphs[id] = Math.max(range[0], Math.min(value, range[1]));
  }
  return {
    v: MODULAR_LOOK_VERSION,
    bodyId,
    hairId: hair?.files[bodyId] ? hair.id : defaultHairFor(manifest, bodyId, stage),
    facialHairId: beard?.files[bodyId] ? beard.id : null,
    outfits: { everyday: outfit },
    colors: { skin: appearance.skin, eyes: appearance.face?.eyeColor ?? manifest.defaults.eyeColor, hair: appearance.hair.color, garments: structuredClone(preset?.colors ?? {}) },
    morphs,
  };
}

/** The look to draw for a person: their stored one when it reads, else the derived one. */
export function lookFor(appearance: Appearance, manifest: ModularManifest, content?: ContentDB, stage?: LifeStage): ModularLook {
  return (appearance.modular ? migrateModularLook(appearance.modular) : null) ?? deriveModularLook(appearance, manifest, content, stage);
}

/** The outfit worn in a category; a category without one falls back to 'everyday'. */
export function outfitFor(look: ModularLook, category: OutfitCategory): ModularOutfit {
  return look.outfits[category] ?? look.outfits.everyday ?? {};
}

/**
 * A copy of `look` that only names things the manifest can draw: an unknown body becomes the default one; hair and garments
 * that do not exist, are not fitted to that body, sit in the wrong slot or exclude each other are dropped. `issues` says what
 * was changed. The input is not modified. With a life `stage` the parts that stage may not wear are dropped first (stageRules.ts).
 */
export function resolveLook(look: ModularLook, manifest: ModularManifest, stage?: LifeStage): { look: ModularLook; issues: string[] } {
  const staged = applyStageRules(look, manifest, stage);
  const issues: string[] = [...staged.issues];
  const out = structuredClone(staged.look);
  let body = findBody(manifest, out.bodyId);
  if (!body) {
    const fallback = manifest.defaults.bodyByFrame.a;
    issues.push(`Unknown body '${out.bodyId}', using '${fallback}'.`);
    out.bodyId = fallback;
    body = findBody(manifest, fallback);
  }
  const bodyId = out.bodyId;
  out.facialHairId ??= null;
  if (out.hairId !== null) {
    const h = findHair(manifest, out.hairId);
    if (!h) { issues.push(`Unknown hairstyle '${out.hairId}' dropped.`); out.hairId = null; }
    else if (!h.files[bodyId]) { issues.push(`Hairstyle '${h.id}' does not fit body '${bodyId}' and was dropped.`); out.hairId = null; }
  }
  const keptByCat: Array<Array<NonNullable<ReturnType<typeof findGarment>>>> = [];
  for (const cat of OUTFIT_CATEGORIES) {
    const src = out.outfits[cat];
    if (!src) continue;
    const kept: ModularOutfit = {};
    const keptDefs = new Map<ModularSlot, NonNullable<ReturnType<typeof findGarment>>>();
    const where = `${cat} outfit`;
    for (const slot of SLOT_PRIORITY) {
      const id = src[slot];
      if (id === undefined) continue;
      const g = findGarment(manifest, id);
      if (!g) { issues.push(`Unknown garment '${id}' dropped from the ${where}.`); continue; }
      if (g.slot !== slot) { issues.push(`Garment '${id}' is a ${g.slot}, not a ${slot}; dropped from the ${where}.`); continue; }
      if (!g.files[bodyId]) { issues.push(`Garment '${id}' does not fit body '${bodyId}' and was dropped from the ${where}.`); continue; }
      if (out.hairId !== null && conflicts(manifest, id, out.hairId)) { issues.push(`Garment '${id}' cannot be worn with hairstyle '${out.hairId}'; dropped from the ${where}.`); continue; }
      const clash = [...keptDefs.entries()].find(([s, k]) => conflicts(manifest, id, k.id)
        || (slot === 'full' && (s === 'top' || s === 'bottom')) || (s === 'full' && (slot === 'top' || slot === 'bottom')));
      if (clash) { issues.push(`Garment '${id}' cannot be worn with '${clash[1].id}'; dropped from the ${where}.`); continue; }
      kept[slot] = id;
      keptDefs.set(slot, g);
    }
    out.outfits[cat] = kept;
    keptByCat.push([...keptDefs.values()]);
  }
  if (out.facialHairId !== null) {
    const f = findFacialHair(manifest, out.facialHairId);
    if (!f) { issues.push(`Unknown facial hair '${out.facialHairId}' dropped.`); out.facialHairId = null; }
    else if (!f.files[bodyId]) { issues.push(`Facial hair '${f.id}' does not fit body '${bodyId}' and was dropped.`); out.facialHairId = null; }
    else {
      const other = (out.hairId !== null && conflicts(manifest, f.id, out.hairId) ? out.hairId : null)
        ?? keptByCat.flat().find((g) => conflicts(manifest, f.id, g.id))?.id ?? null;
      if (other) { issues.push(`Facial hair '${f.id}' cannot be worn with '${other}'; dropped.`); out.facialHairId = null; }
    }
  }
  return { look: out, issues };
}
