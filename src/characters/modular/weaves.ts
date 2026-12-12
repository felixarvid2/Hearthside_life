import type { Weave } from './textiles';

// Coordinates in metres on the unposed garment. Fade each thread frequency
// before it reaches two pixels per cycle, so distant characters don't shimmer.
export const threads = `
  float yarn(float t) {
    return cos(6.2831853*t) * (1.0-smoothstep(0.20,0.50,fwidth(t)));
  }
  float lint(vec2 p) {
    return yarn(p.x+0.72*p.y)*yarn(p.y-0.31*p.x)
      + 0.6*yarn(1.43*p.y+0.37*p.x)*yarn(0.89*p.x-0.61*p.y);
  }
`;

// One snippet per weave, compiled with the existing print. The dyes and
// contrasting trims get the same texture without an extra texture sample.
const weaves: Record<Weave, string> = {
  smooth: '',
  plain: 'cloth *= 1.0 + 0.060*lint(st*85.0);',
  rib: 'cloth *= 1.0 + 0.15*yarn(st.x*49.0) + 0.045*yarn(st.y*86.0);',
  knit: `
    float wale = st.x*45.0;
    float loop = st.y*61.0 - 0.84*abs(fract(wale)-0.5);
    cloth *= 1.0 + 0.15*yarn(wale) + 0.20*yarn(loop)*(1.0-smoothstep(0.18,0.48,fwidth(wale)));
  `,
  twill: 'cloth *= 1.0 + 0.095*yarn(dot(st,vec2(65.0,-54.0)));',
  denim: `
    float twill = yarn(dot(st,vec2(76.0,-57.0)));
    cloth *= 1.0 + 0.095*twill + 0.085*lint(st*vec2(25.0,56.0));
    cloth += vec3(0.006,0.008,0.01)*(1.0+twill);
  `,
  linen: `
    vec2 slub = st*vec2(53.0,68.0);
    cloth *= 1.0 + 0.095*yarn(slub.x + 0.12*sin(slub.y*0.79))
      + 0.105*yarn(slub.y + 0.11*sin(slub.x*0.53)) + 0.06*lint(st*vec2(10.0,41.0));
  `,
  canvas: 'cloth *= 1.0 + 0.18*yarn(st.x*51.0)*yarn(st.y*51.0);',
  satin: `
    float fold = yarn(st.x*6.0 + 0.43*sin(st.y*7.0 + vCut.z*9.0));
    cloth *= 1.0 + 0.16*fold;
    cloth += 0.021*pow(max(0.0,0.5+0.5*fold),4.0);
  `,
  nap: 'cloth *= 1.0 + 0.115*lint(st*49.0) + 0.07*lint(st*87.0);',
  grain: 'cloth *= 1.0 + 0.09*lint(st*vec2(58.0,89.0));',
};

export function weaveCode(weave: Weave): string {
  return `vec2 st = vec2(vCut.x+vCut.z*0.52, vCut.y+vCut.z*0.16);
    ${weaves[weave]}`;
}
