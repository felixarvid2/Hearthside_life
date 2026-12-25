import { details, finishFor, notions } from './tailoring';
import { trimFor } from './trims';
import { fabricFor, type Weave } from './textiles';
import { threads, weaveCode } from './weaves';
import { prints } from './prints';
import type * as THREE from 'three';
import type { BodyPresetDef, GarmentDef } from './types';

type Youth = { value: number };
interface SurfaceOptions {
  ease?: number;
  layers?: { lining: THREE.Vector4; base: THREE.Vector4 };
  slot?: GarmentDef['slot'];
  /** Jacket coverage, waistband height, boot height and tuck flag. */
  fit?: THREE.Vector4;
  shorts?: boolean;
  tuckBoots?: boolean;
  looseHem?: boolean;
  coatHem?: { value: number };
  aboveCoat?: boolean;
  tailored?: boolean;
  finish?: string;
  drape?: string;
  weave?: Weave;
}

// Use the two UBC bind poses as a common cutting pattern in metres, before
// skinning. The pattern follows the fabric through every pose.
function surface(mat: THREE.Material, body: BodyPresetDef, youth: Youth, style: string, print: string, options: SurfaceOptions): void {
  const { ease = 0, layers, slot = '', fit, tuckBoots, coatHem, looseHem, aboveCoat, shorts = false, weave, tailored, finish = '', drape = '' } = options;
  const base = body.base ?? body.id;
  if (base !== 'ubc_male' && base !== 'ubc_female') return;
  const scale = base === 'ubc_male' ? 'vec3(1.0)' : 'vec3(1.12, 1.04, 1.0)';
  const previous = mat.onBeforeCompile;
  mat.onBeforeCompile = (shader, renderer) => {
    previous.call(mat, shader, renderer);
    shader.uniforms.uYouth = youth;
    if (fit) shader.uniforms.uFit = { value: fit };
    if (coatHem) shader.uniforms.uCoatHem = coatHem;
    if (layers) {
      shader.uniforms.uLining = { value: layers.lining };
      shader.uniforms.uBase = { value: layers.base };
    }
    shader.vertexShader = (tailored ? 'attribute vec4 _seam; varying vec4 vSeam;\n' : '') + 'uniform float uCoatHem; uniform vec4 uFit; uniform float uYouth; varying vec3 vCut;\n' + shader.vertexShader
      .replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
        vCut = position * ${scale};`)
      .replace('#include <morphnormal_vertex>', tailored ? '#include <morphnormal_vertex>' : `#include <morphnormal_vertex>
        // The young morph moves the chest but leaves adult muscle highlights.
        // Round the shading across the torso, preserving seams and the neck.
        float panel = smoothstep(0.94, 1.12, vCut.y) * (1.0-smoothstep(1.40, 1.53, vCut.y))
          * (1.0-smoothstep(0.14, 0.235, abs(vCut.x)));
        vec3 roundN = normalize(vec3(vCut.x * 0.68, max(0.0,vCut.y-1.34), vCut.z + 0.052));
        objectNormal = normalize(mix(objectNormal, roundN, panel * (uYouth * 0.94 + ${ease > 0 ? '0.32 * (1.0 - uYouth)' : '0.0'})));`)
      .replace('#include <morphtarget_vertex>', tailored ? `#include <morphtarget_vertex>
        vCut = transformed * ${scale};
        vSeam = _seam;
        ${aboveCoat ? `
        transformed.xz += (transformed.xz+vec2(0.,0.025))*0.16*min(1.0,uFit.x);` : ''}
        ${tuckBoots ? `
        // Narrow legs go into the boot. Wide hems fall outside it. Bend
        // towards each ankle's centre, keeping the inseams separate.
        if (uFit.z>0.124 && abs(_seam.x-2.0)<0.1 && position.y<0.58) {
          vec2 axis = vec2(sign(position.x)*${base === 'ubc_male' ? '0.125' : '0.117'},-0.085);
          float enter = 1.0-smoothstep(uFit.z-0.009,uFit.z+0.104,position.y);
          transformed.xz = mix(transformed.xz,axis,enter*0.46);
        }` : ''}
        ${slot === 'bottom' || slot === 'full' ? `
        // The skirt gathers under the shell. Let it flare back out once
        // clear of the actual hem of the outer garment.
        float under = smoothstep(uCoatHem-0.155,uCoatHem+0.035,position.y);
        float skirt = step(2.5,_seam.x);
        float takeIn = 0.112 + skirt*(0.059+0.138*(1.0-smoothstep(0.56,0.98,position.y)));
        if (_seam.x>1.5 && _seam.x<3.5) {
          transformed.xz -= (transformed.xz+vec2(0.,0.02))*takeIn*under;
        } else if (_seam.x<1.5) {
          transformed -= objectNormal * 0.008 * min(uFit.x,1.0);
        }` : ''}
        ${slot === 'top' ? `
        // Take in tops above a high waist. Otherwise add room across
        // the waistband and follow its curve as the hem settles over it.
        float below = 1.0-smoothstep(uFit.y-0.01,uFit.y+0.086,position.y);
        float tuck = ${looseHem ? '0.0' : 'below * max(mod(uFit.w,2.0),min(1.0,uFit.x))'};
        vec2 radial = transformed.xz + vec2(0.0,0.02);
        transformed.xz += radial * (${looseHem ? '0.033' : '0.105'} * below - 0.30 * tuck);
        transformed -= objectNormal * 0.007 * min(uFit.x,1.0);` : ''}` : `#include <morphtarget_vertex>
        vCut = transformed * ${scale};
        transformed += objectNormal * ${ease.toFixed(3)} * (0.32 + 0.68*uYouth) * (0.55 + 0.45*panel) * smoothstep(0.99,1.12,vCut.y);
        ${slot === 'top' ? `
        // Allow for a jacket over the top, and tuck into high waists.
        float hem = 1.0 - smoothstep(1.085,1.23,vCut.y);
        vec2 radial = transformed.xz + vec2(0.0,0.04);
        transformed.xz += radial * mix(0.065,-0.045,mod(uFit.w,2.0)) * hem;
        transformed.xz -= radial * 0.068*min(uFit.x,1.0) * (1.0-smoothstep(0.18,0.29,abs(vCut.x)));
        transformed -= objectNormal * 0.006*min(uFit.x,1.0);` : ''}
        ${slot === 'outer' ? `
        transformed.xz += (transformed.xz + vec2(0.0,0.04)) * 0.075
          * (1.0-smoothstep(0.15,0.245,abs(vCut.x))) * smoothstep(0.86,1.075,vCut.y);` : ''}
        ${shorts ? `
        // Level both leg openings while keeping the two legs apart.
        float hem = 1.0 - smoothstep(0.73,0.80,vCut.y);
        transformed.y = mix(transformed.y, 0.717 / ${scale}.y, hem * 0.84);
        transformed.xz += (transformed.xz - vec2(sign(vCut.x)*0.12,-0.05)) * hem * 0.11;` : ''}`);
    if (drape) shader.vertexShader = shader.vertexShader.replace('#include <skinning_vertex>', '#include <skinning_vertex>\n' + drape);
    shader.fragmentShader = `uniform vec4 uFit; uniform float uYouth; uniform vec4 uLining; uniform vec4 uBase;
      varying vec3 vCut;
      ${tailored ? 'varying vec4 vSeam;' : ''}
      ${weave ? threads : ''}
      // Lay a repeat of k cells per metre around the body, or along an arm.
      // z is the stretch of a cell, so a motif keeps its shape on a full skirt.
      vec3 laid(float k) {
        if (${tailored ? 'abs(vSeam.x-1.0) < 0.5' : 'abs(vCut.x) > 0.225 && vCut.y > 1.22'}) {
          float round = floor(k*0.42+0.5);
          return vec3(atan(vCut.z+0.04,1.455-vCut.y)*0.1591549*round, abs(vCut.x)*k, 1.0);
        }
        vec2 r = vec2(vCut.x,vCut.z+0.035);
        float top = 0.13*smoothstep(1.36,1.45,vCut.y);
        r.y = (r.y < 0.0 ? -1.0 : 1.0)*max(abs(r.y),top);
        float cells = floor(k*0.95+0.5);
        return vec3(atan(r.x,r.y)*0.1591549*cells, vCut.y*k, clamp(length(r)*6.28318*k/cells,0.7,2.4));
      }
      float inside(float d) {
        float aa = max(0.0001, fwidth(d)*0.55);
        return 1.0-smoothstep(-aa,aa,d);
      }
      ${finish ? notions : ''}
    ` + shader.fragmentShader
      .replace('#include <color_fragment>', `#include <color_fragment>
        vec3 cloth = diffuseColor.rgb;
        vec3 cream = vec3(0.92,0.82,0.65);
        float xCut = abs(vCut.x);
        float yCut = vCut.y;
        vec3 ink = cloth*0.36;
        vec3 gold = vec3(0.97,0.47,0.084);
        ${tailored && (slot === 'top' || slot === 'full') ? `
          // Only the centre front can show through an open jacket here.
          if (uFit.x > 1.5 && vSeam.x < 1.5 && yCut > 1.20 && xCut > 0.143) discard;` : ''}
        { ${print} }
        { ${details(finish)} }
        ${tailored ? trimFor(style) : ''}
        ${weave ? weaveCode(weave) : ''}
        diffuseColor.rgb = cloth;`);
  };
  mat.customProgramCacheKey = () => 'ubc-fabric-' + base + style + '-' + finish + ease + slot + aboveCoat + looseHem + tuckBoots + shorts + tailored + drape + (weave ?? '');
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
export function lineShirt(mat: THREE.Material, body: BodyPresetDef, youth: Youth, lining: THREE.Vector4, base: THREE.Vector4, fit: THREE.Vector4): void {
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
    }
    if (uYouth > 0.0 && yCut > 1.58 && vCut.z > 0.025) {
      // Softly warm the cheeks below the sockets using the morphed position.
      vec2 cheek = (vec2(xCut,yCut) - vec2(0.052,1.662)) / vec2(0.032,0.020);
      float blush = exp(-dot(cheek,cheek)) * uYouth;
      cloth *= vec3(1.0+0.19*blush,1.0-0.18*blush,1.0-0.11*blush);
      cloth += vec3(0.027,0.004,0.002)*blush;
    }
    // The painted top band is only for a bare chest; a singlet shows skin at the sides.
    if (uFit.w > 1.5 && yCut > 1.2 && yCut < 1.47) {
      float painted = dot(cloth / max(diffuse, vec3(0.001)),vec3(0.33333));
      cloth = mix(diffuse*0.72,cloth,smoothstep(0.46,0.6,painted));
    }
    // The source texture contains fixed dark shorts. Replace just that
    // portion with a fitted, opaque cut in the same coordinates as the skin.
    float cut = uBase.w;
    if (cut > 0.5 && yCut > 0.56 && yCut < 1.18) {
      float front = smoothstep(-0.13,0.015,vCut.z);
      float waist = (cut == 2.0 ? 1.124 : 1.064) + xCut * 0.08;
      float leg = 0.905 + 0.125*smoothstep(0.034,0.21,xCut) + 0.009*front;
      if (cut == 2.0) leg -= 0.032;
      if (cut == 3.0) {
        float strap = waist - 0.021;
        float panel = 0.91 + 0.14*smoothstep(0.016,mix(0.043,0.16,front),xCut);
        leg = min(strap,panel);
      }
      if (cut >= 4.0) leg = (cut == 4.0 ? 0.799 : cut == 5.0 ? 0.735 : cut == 7.0 ? 0.69 : 0.63) + 0.018*front;
      float seam = min(yCut-leg, waist-yCut);
      // The unprinted skin map has a linear luminance around 0.72.
      float texel = dot(cloth / max(diffuse, vec3(0.001)),vec3(0.33333));
      float edge = smoothstep(1.075,1.14,yCut) + 1.0 - smoothstep(0.63,0.72,yCut);
      vec3 skin = mix(diffuse*0.72,cloth,edge*smoothstep(0.24,0.54,texel));
      vec3 fabric = uBase.rgb;
      if (cut == 7.0) {
        vec2 checks = abs(fract(vec2(vCut.x+0.38*vCut.z,yCut)*14.0)-0.5);
        float bands = inside(checks.x-0.18) + inside(checks.y-0.18);
        fabric = mix(fabric,cream,0.17*bands);
      }
      float belt = waist - yCut;
      float elastic = cut >= 4.0 ? 0.043 : 0.018;
      fabric *= mix(1.0,0.52,inside(min(belt-elastic,yCut-leg-0.009)));
      if (cut >= 4.0) {
        fabric = mix(fabric,cream,inside(abs(belt-0.011)-0.003));
        fabric = mix(fabric,cream,inside(abs(belt-0.028)-0.003));
        float fly = abs(xCut - 0.058 - (yCut-0.91)*0.4);
        fabric *= 1.0 - 0.33*inside(fly-0.004)*front*inside(0.91-yCut);
      }
      cloth = mix(skin, fabric, inside(-seam));
    }`, { layers: { lining, base }, fit });
}

export function tailor(mat: THREE.Material, g: GarmentDef, body: BodyPresetDef, youth: Youth, fit: THREE.Vector4, tailored = false, drape = '', coatHem = { value: 2 }): void {
  const fabric = fabricFor(g.id);
  const primary = g.colorRegions.find((r) => r.id === 'main') ?? g.colorRegions[0];
  const aboveCoat = tailored && (g.slot === 'bag' || g.id === 'scarf');
  if (primary && !primary.materials.includes(mat.name)) {
    if (aboveCoat) surface(mat, body, youth, 'straps', '', { tailored, aboveCoat, slot: g.slot, fit });
    return;
  }
  if ('roughness' in mat) mat.roughness = fabric.roughness;
  if ('metalness' in mat) mat.metalness = 'metalness' in fabric ? fabric.metalness : 0;
  if (!tailored && !['top', 'outer', 'bottom', 'full'].includes(g.slot)) return;
  const style = Object.hasOwn(prints, g.id) ? g.id : designs[g.id] ?? 'plain';
  const ease = g.slot === 'outer' ? 0.024 : g.slot === 'bottom' ? 0.004 : 0.012;
  const finish = tailored ? finishFor(g.id) : '';
  const replaced = (style === 'zip' && g.slot === 'outer') || ['ringer', 'bib', 'denim', 'tape', 'trail_cargos'].includes(style);
  const print = tailored && replaced ? '' : patterns[style]!;
  surface(mat, body, youth, style, print, {
    aboveCoat, coatHem, looseHem: g.id === 'tunic' || g.id === 'peplum_top',
    tuckBoots: (g.slot === 'bottom' || g.slot === 'full') &&
      !['trousers_wide', 'jeans_flared', 'culottes', 'jumpsuit'].includes(g.id),
    tailored, finish, drape, ease, slot: g.slot, fit, weave: fabric.weave, shorts: g.id === 'shorts_mid',
  });
}

// Named designs share programs across colourways and garments on each frame.
// Distances use the morphed bind pose, before the skeleton bends the sleeves.
const designs: Record<string, string> = {
  tee_cap: 'ringer', tee_long: 'breton', longsleeve_scoop: 'breton',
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
  ...prints,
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

    if (vCut.z > 0.0 && xCut < 0.17) {
      vec2 p = vec2(xCut,yCut-1.295);
      float head = min(length(p*vec2(0.92,1.04))-0.086,length(p-vec2(0.073,0.061))-0.035);
      cloth = mix(cloth, ink, inside(head-0.008));
      cloth = mix(cloth, gold, inside(head));
      cloth = mix(cloth, cream, inside(length((p+vec2(0.0,0.034))*vec2(0.75,1.0))-0.033));
      float dots = min(length(p-vec2(0.036,0.012)),length(p+vec2(0.0,0.022)));
      cloth = mix(cloth, vec3(0.05,0.022,0.014), inside(dots-0.011));
    }`,
  flowers: `
    vec3 uv = laid(9.0);
    uv.x += 0.5*mod(floor(uv.y),2.0);
    vec2 p = (fract(uv.xy)-0.5)*vec2(uv.z,1.0);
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
    // Follow the cloth around the body, and along the arm on a sleeve.
    vec2 grid = abs(fract(laid(10.5).xy)-0.5);
    cloth = mix(cloth,ink,0.3*(inside(grid.x-0.17)+inside(grid.y-0.17)));
    float pin = max(inside(abs(grid.x-0.34)-0.018),inside(abs(grid.y-0.34)-0.018));
    cloth = mix(cloth,cream,0.42*pin);`,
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
