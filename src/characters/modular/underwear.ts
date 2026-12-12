import type { Hex } from '../../core/types';

// These are fitted fabric layers on the UBC body, independent of the outfit
// category. The absence of a selection keeps the original painted base layer.
export const UNDERWEAR = [
  { id: 'briefs', label: 'Classic briefs', cut: 1 },
  { id: 'high_waist', label: 'High waist', cut: 2 },
  { id: 'thong', label: 'Thong', cut: 3 },
  { id: 'trunks', label: 'Sport trunks', cut: 4 },
  { id: 'boxer_briefs', label: 'Boxer briefs', cut: 5 },
  { id: 'long_boxers', label: 'Long boxers', cut: 6 },
] as const;
export type Underwear = { id: typeof UNDERWEAR[number]['id']; color: Hex };
export const baseColor: Hex = '#304260';

export function underwearStyle(id: unknown) {
  return UNDERWEAR.find((style) => style.id === id);
}
