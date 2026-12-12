import type { Hex, LifeStage } from '../../core/types';

// These are fitted fabric layers on the UBC body, independent of the outfit
// category. The absence of a selection keeps the original painted base layer.
export const UNDERWEAR = [
  { id: 'briefs', label: 'Classic briefs', material: 'Cotton', cut: 1 },
  { id: 'high_waist', label: 'High waist', material: 'Cotton', cut: 2 },
  { id: 'thong', label: 'Thong', material: 'Stretch jersey', cut: 3 },
  { id: 'trunks', label: 'Sport trunks', material: 'Stretch jersey', cut: 4 },
  { id: 'boxer_briefs', label: 'Boxer briefs', material: 'Cotton', cut: 5 },
  { id: 'long_boxers', label: 'Long boxers', material: 'Stretch jersey', cut: 6 },
  { id: 'check_boxers', label: 'Check boxers', material: 'Cotton', cut: 7 },
] as const;
type Style = typeof UNDERWEAR[number];
export type Underwear = { id: Style['id']; color: Hex };
export const baseColor: Hex = '#304260';

const teenStyles = UNDERWEAR.filter(({ id }) => id === 'boxer_briefs' || id === 'long_boxers' || id === 'check_boxers');
export function underwearFor(stage: LifeStage): readonly Style[] {
  if (stage === 'teen') return teenStyles;
  if (stage === 'youngAdult' || stage === 'adult' || stage === 'elder') return UNDERWEAR;
  return [];
}

// Save migration validates catalogue ids before the person's stage is known.
export function underwearStyle(id: unknown, stage?: LifeStage) {
  return (stage ? underwearFor(stage) : UNDERWEAR).find((style) => style.id === id);
}
