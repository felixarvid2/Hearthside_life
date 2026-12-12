import type * as THREE from 'three';
import type { BodyPresetDef, GarmentDef } from './types';

type Youth = { value: number };

// Use the two UBC bind poses as a common cutting pattern in metres, before
// skinning. The pattern follows the fabric through every pose.
function surface(mat: THREE.Material, body: BodyPresetDef, youth: Youth, style: string, print: string, ease = 0, lining?: THREE.Vector4, shirt = false): void {
  const base = body.base ?? body.id;
  if (base !== 'ubc_male' && base !== 'ubc_female') return;
  const scale = base === 'ubc_male' ? 'vec3(1.0)' : 'vec3(1.12, 1.04, 1.0)';
  const previous = mat.onBeforeCompile;
  mat.onBeforeCompile = (shader, renderer) => {
    previous.call(mat, shader, renderer);
    shader.uniforms.uYouth = youth;
    if (lining) shader.uniforms.uLining = { value: lining };
    shader.vertexShader = 'uniform float uYouth; varying vec3 vCut;\n' + shader.vertexShader
      .replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
        vCut = position * ${scale};`)
      .replace('#include <morphnormal_vertex>', `#include <morphnormal_vertex>
        // The young morph moves the chest but leaves adult muscle highlights.
        // Round the shading across the torso, preserving seams and the neck.
        float panel = smoothstep(0.94, 1.12, vCut.y) * (1.0-smoothstep(1.40, 1.53, vCut.y))
          * (1.0-smoothstep(0.14, 0.235, abs(vCut.x)));
        vec3 roundN = normalize(vec3(vCut.x * 0.68, max(0.0,vCut.y-1.34), vCut.z + 0.052));
        objectNormal = normalize(mix(objectNormal, roundN, panel * (uYouth * 0.94 + ${ease > 0 ? '0.32 * (1.0 - uYouth)' : '0.0'})));`)
      .replace('#include <morphtarget_vertex>', `#include <morphtarget_vertex>
        vCut = transformed * ${scale};
        transformed += objectNormal * ${ease.toFixed(3)} * (0.32 + 0.68*uYouth) * (0.55 + 0.45*panel) * smoothstep(0.99,1.12,vCut.y);
        ${shirt ? `// Let the hem hang over waistbands, including during hip rotation.
        float hem = 1.0 - smoothstep(1.085,1.24,vCut.y);
        transformed.xz += (transformed.xz + vec2(0.0,0.04)) * 0.105 * hem;` : ''}`);
    shader.fragmentShader = `uniform float uYouth; uniform vec4 uLining;
      varying vec3 vCut;
      float inside(float d) {
        float aa = max(0.0001, fwidth(d)*0.55);
        return 1.0-smoothstep(-aa,aa,d);
      }
    ` + shader.fragmentShader
      .replace('#include <color_fragment>', `#include <color_fragment>
        vec3 cloth = diffuseColor.rgb;
        vec3 cream = vec3(0.92,0.82,0.65);
        float xCut = abs(vCut.x);
        float yCut = vCut.y;
        vec3 ink = cloth*0.36;
        vec3 gold = vec3(0.97,0.47,0.084);
        ${print}
        diffuseColor.rgb = cloth;`);
  };
  mat.customProgramCacheKey = () => 'ubc-fabric-' + base + style + ease + shirt;
}

// Some bibs are separate islands of cloth. Continue the straps across
// the undershirt in the same colour, even when the player recolours it.
const bibCut = `min(max(xCut-0.134,yCut-1.393),abs(xCut-0.086)-0.034)`;
export function setLining(lining: THREE.Vector4, id?: string, color?: THREE.Color): void {
  const design = id && designs[id];
  if (!color || (design !== 'bib' && design !== 'teddy')) { lining.w = 0; return; }
  lining.set(color.r, color.g, color.b, design === 'bib' ? 1 : 2);
}

/** A cotton base layer for children's bibs, straps and open necklines.
 * Draw on exposed skin only, using the existing garment masks. */
export function lineShirt(mat: THREE.Material, body: BodyPresetDef, youth: Youth, lining: THREE.Vector4): void {
  surface(mat, body, youth, 'lining', `
    if ((uYouth > 0.99 || uLining.w > 0.5) && yCut > 0.97 && yCut < 1.62 && xCut < 0.34) {
      float collar = 1.48 + 0.15 * smoothstep(0.022,0.114,xCut);
      float sleeve = 0.29 + 0.04 * (yCut-1.36);
      float hem = min(collar-yCut, sleeve-xCut);
      vec3 lining = cream;
      if (uLining.w > 0.5) {
        float cover = uLining.w > 1.5 ? 1.0 : inside(${bibCut});
        lining = mix(cream, uLining.rgb, cover);
        if (uLining.w < 1.5) {
          lining = mix(lining, gold, inside(length(vec2(xCut-0.086,yCut-1.348))-0.016));
        }
      }
      cloth = mix(cloth, lining * (hem < 0.014 ? 0.76 : 1.0), smoothstep(-0.002,0.002,hem));
    }`, 0, lining);
}

export function tailor(mat: THREE.Material, g: GarmentDef, body: BodyPresetDef, youth: Youth): void {
  if (!['top', 'outer', 'bottom', 'full'].includes(g.slot)) return;
  const style = designs[g.id] ?? 'plain';
  const ease = g.slot === 'outer' ? 0.024 : g.slot === 'bottom' ? 0.004 : 0.012;
  surface(mat, body, youth, style, patterns[style]!, ease, undefined, g.slot === 'top');
}

// Named designs share programs across colourways and garments on each frame.
// Distances use the morphed bind pose, before the skeleton bends the sleeves.
const designs: Record<string, string> = {
  tshirt_crew: 'ringer', tee_cap: 'ringer', tee_long: 'breton', longsleeve_scoop: 'breton',
  raglan_tee: 'raglan', rugby_top: 'rugby', polo_like: 'rugby', sweater_crew: 'knit',
  sweatshirt: 'mountain', hoodie_pullover: 'hood', hoodie_up: 'hood',
  romper: 'teddy', dress_tshirt: 'flowers', dress_aline: 'flowers', sundress: 'flowers',
  pinafore_dress: 'bib', dungaree_shorts: 'bib', overalls: 'bib',
  skirt_aline: 'check', skirt_midi: 'check', shacket: 'check', blouse_long: 'check',
  raincoat: 'zip', windbreaker: 'zip', bomber: 'zip', tracksuit: 'zip',
  jeans_slim: 'denim', jeans_straight: 'denim', jeans_flared: 'denim', shorts_mid: 'denim',
  joggers: 'tape', track_pants: 'tape', leggings: 'tape',
};

const patterns: Record<string, string> = {
  plain: '',
  ringer: `
    float trim = min(1.48 + 0.18*smoothstep(0.034,0.18,xCut) - yCut, 0.404-xCut);
    cloth = mix(cloth, ink, inside(trim));
    cloth = mix(cloth, cream, inside(abs(trim-0.007)-0.003));`,
  breton: `
    float band = abs(fract(yCut/0.078)-0.5);
    cloth = mix(cloth,cream,inside(band-0.17) * inside(yCut-1.42));`,
  raglan: `
    float seam = xCut - 0.14 - 0.34*(1.46-yCut);
    cloth = mix(cream, cloth, inside(-seam));
    cloth = mix(cloth,ink,inside(abs(seam)-0.005));
    if (vCut.z > 0.0 && xCut < 0.16) {
      vec2 p = vec2(xCut,yCut-1.32);
      cloth = mix(cloth, gold, inside(length(p)-0.086));
      cloth = mix(cloth, ink, inside(abs(length(p)-0.074)-0.006));
      cloth = mix(cloth, diffuseColor.rgb, inside(abs(p.y-0.018+0.65*p.x)-0.012)*inside(p.x-0.052));
    }`,
  rugby: `
    float band = abs(fract((yCut-1.18)/0.22)-0.5);
    cloth = mix(cloth,cream,inside(band-0.2));
    cloth = mix(cloth,ink,inside(abs(band-0.26)-0.025));`,
  knit: `
    float yoke = abs(yCut - 1.355 - 0.07*xCut);
    float diamond = abs(fract(vCut.x/0.081)-0.5) + yoke/0.082;
    cloth = mix(cloth, ink, inside(yoke-0.081) + inside(yCut-1.094));
    cloth = mix(cloth, cream, inside(abs(diamond-0.4)-0.09)+inside(abs(yoke-0.063)-0.006));
    cloth = mix(cloth, gold, inside(diamond-0.16));`,
  mountain: `
    if (vCut.z > 0.0 && xCut < 0.18) {
      vec2 p = vec2(vCut.x,yCut-1.315);
      float ridge = max(0.025-abs(p.x+0.032),0.065-1.28*abs(p.x-0.038));
      cloth = mix(cloth,gold,inside(length(p-vec2(-0.034,0.037))-0.052));
      cloth = mix(cloth,cream,inside(max(p.y-ridge,-0.052-p.y)));
      cloth = mix(cloth,ink,inside(max(p.y-ridge+0.034,-0.052-p.y)));
    }`,
  hood: `
    float lace = length(vec2(xCut-0.048,yCut-1.35));
    if (vCut.z > 0.0) {
      cloth = mix(cloth, cream, inside(max(abs(xCut-0.048)-0.005,1.35-yCut)));
      cloth = mix(cloth, gold, inside(lace-0.009));
      float pocket = max(abs(yCut-1.175)-0.066,xCut-0.137+max(yCut-1.15,0.0)*0.58);
      cloth = mix(cloth, ink, inside(pocket)*0.48 + inside(abs(pocket)-0.004)*0.44);
    }
    cloth = mix(cloth,ink,inside(yCut-1.084)+inside(0.65-xCut));`,
  teddy: `
    if (yCut > 1.32) discard;
    if (vCut.z > 0.0 && xCut < 0.17) {
      vec2 p = vec2(xCut,yCut-1.205);
      float head = min(length(p*vec2(0.92,1.04))-0.086,length(p-vec2(0.073,0.061))-0.035);
      cloth = mix(cloth, ink, inside(head-0.008));
      cloth = mix(cloth, gold, inside(head));
      cloth = mix(cloth, cream, inside(length((p+vec2(0.0,0.034))*vec2(0.75,1.0))-0.033));
      float dots = min(length(p-vec2(0.036,0.012)),length(p+vec2(0.0,0.022)));
      cloth = mix(cloth, vec3(0.05,0.022,0.014), inside(dots-0.011));
    }`,
  flowers: `
    vec2 uv = vec2(vCut.x+0.32*vCut.z,yCut)*9.0;
    uv.x += 0.5*mod(floor(uv.y),2.0);
    vec2 p = fract(uv)-0.5;
    float petals = length(p) - 0.165 - 0.049*cos(atan(p.y,p.x)*5.0);
    cloth = mix(cloth, cream, inside(petals));
    cloth = mix(cloth, gold, inside(length(p)-0.073));
    cloth = mix(cloth, ink, inside(abs(yCut-1.124)-0.025));`,
  bib: `
    if (yCut > 1.312) discard;
    float bib = ${bibCut};
    cloth = mix(cloth, cream, inside(-bib)*smoothstep(1.19,1.31,yCut));
    float pocket = max(xCut-0.084,abs(yCut-1.231)-0.064);
    cloth = mix(cloth, ink, inside(pocket)*0.5 + inside(abs(yCut-1.088)-0.021)*0.68);
    cloth = mix(cloth, cream, inside(abs(pocket)-0.003)*0.68);`,
  check: `
    vec2 grid = abs(fract(vec2(vCut.x+0.55*vCut.z,yCut)/0.126)-0.5);
    cloth = mix(cloth,ink,0.42*(inside(grid.x-0.16)+inside(grid.y-0.16)));
    cloth = mix(cloth,cream,0.48*inside(abs(min(grid.x,grid.y)-0.32)-0.022));`,
  zip: `
    if (vCut.z > 0.0) {
      cloth = mix(cloth,ink,inside(xCut-0.015));
      cloth = mix(cloth,cream,inside(xCut-0.004));
      cloth = mix(cloth,gold,inside(max(xCut-0.012,abs(yCut-1.36)-0.033)));
    }
    cloth = mix(cloth,ink,inside(0.63-xCut));
    cloth = mix(cloth,cream,inside(abs(xCut-0.657)-0.009));`,
  denim: `
    float fold = abs(yCut-0.925-0.58*(0.23-xCut));
    if (vCut.z > 0.0 && xCut > 0.094) {
      cloth = mix(cloth,ink,inside(fold-0.009));
      cloth = mix(cloth,gold,0.75*inside(abs(fold-0.012)-0.003));
    }
    cloth = mix(cloth,ink,inside(abs(yCut-1.085)-0.02));
    cloth = mix(cloth, cream, 0.065*exp(-140.0*(yCut-0.48)*(yCut-0.48)));`,
  tape: `
    float edge = abs(vCut.z+0.058);
    float tape = inside(abs(edge-0.019)-0.007)*smoothstep(0.143,0.183,xCut);
    cloth = mix(cloth, cream, tape);`,
};
