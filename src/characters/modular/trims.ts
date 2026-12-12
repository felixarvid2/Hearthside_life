// The offline cutter exports _SEAM in bind space. x selects the panel,
// y measures from the hem, z from the neck or waist, w from the facing.
// These lines stay the same distance from an edge even on a V or a curve.
const finishing = `
  float edgeDistance = min(vSeam.y, min(vSeam.z, abs(vSeam.x - 3.0) < 0.1 ? 1.0 : abs(vSeam.w)));
  cloth *= 1.0 - 0.21 * inside(edgeDistance - 0.003);
  float thread = inside(abs(edgeDistance - 0.007) - 0.0013);
  cloth = mix(cloth, mix(cream, cloth, 0.66), thread * 0.39);
`;

export function trimFor(style: string): string {
  const ringer = style === 'ringer';
  const rib = ['knit', 'cloud_knit', 'hood', 'mountain', 'college_jacket', 'zip'].includes(style);
  return `
    if (vSeam.x < 1.5) {
      float sleeve = step(0.55, vSeam.x);
      float band = mix(vSeam.z, vSeam.w + ${rib ? '0.052' : '0.021'}, sleeve);
      float facing = min(vSeam.z, abs(vSeam.w));
      ${ringer ? `
        float trim = mix(vSeam.z, vSeam.y, sleeve);
        cloth = mix(cloth, ink, inside(trim-0.022));
        cloth = mix(cloth, cream, inside(abs(trim-0.017)-0.0025));`
        : `
        cloth *= 1.0 - 0.22 * inside(mix(facing-0.017, vSeam.w, sleeve));`}
      ${rib ? `
        float ribbing = max(inside(band - mix(0.019, 0.052, sleeve)), inside(vSeam.y-0.052));
        cloth *= 1.0 - ribbing * (0.18 + 0.07 * yarn((1.0-sleeve)*vCut.x*88.0 + vCut.y*90.0*sleeve));` : ''}
      cloth *= 1.0 - 0.09 * inside(vSeam.y-0.019);
    }
    ${finishing}`;
}
