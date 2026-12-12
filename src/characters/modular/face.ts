import * as THREE from 'three';
import type { LifeStage } from '../../core/types';
import type { BodyPresetDef } from './types';

// Landmarks in metres in the two Universal Base Characters' bind meshes. Second builds
// and life stages use relative morphs on these same vertices.
const landmarks = new Map([
  ['ubc_male', { eye: 1.700, center: 0.033, mouth: 1.625 }],
  ['ubc_female', { eye: 1.658, center: 0.037, mouth: 1.586 }],
]);

/** Relax the inward-sloping brows and lift the corners of the resting mouth. The
 * lashes share the brow primitive, so move the skin and hair with the same falloff.
 * Only positions are private here. Preserve the authored normals at UV seams and
 * the vertex order used by morphs, skin weights and clothing masks. */
export function softenFace(g: THREE.BufferGeometry, body: BodyPresetDef, material: string, youngIndex?: number): ((stage: LifeStage) => void) | undefined {
  const face = landmarks.get(body.base ?? body.id);
  if (!face || !g.morphTargetsRelative) return;
  const brow = body.browMaterials?.includes(material);
  const eyes = body.eyeMaterials?.includes(material);
  if (!brow && !eyes && !body.skinMaterials.includes(material)) return;
  const source = g.getAttribute('position');
  const young = youngIndex === undefined ? undefined : g.morphAttributes.position?.[youngIndex];
  const p = source.clone();
  const { smoothstep } = THREE.MathUtils;
  if (!eyes) for (let i = 0; i < p.count; i++) {
    const x = Math.abs(p.getX(i)), y = p.getY(i), z = p.getZ(i);
    const front = smoothstep(z, 0.045, 0.075);
    if (!front) continue;
    const browLift = smoothstep(y - face.eye, 0.005, 0.021)
      * (1 - smoothstep(y - face.eye, 0.035, 0.065)) * (1 - smoothstep(x, 0.008, 0.055));
    const lid = (1 - smoothstep(Math.abs(x - face.center), 0.002, 0.020))
      * smoothstep(y - face.eye, -0.007, 0) * (1 - smoothstep(y - face.eye, 0.005, 0.019));
    const smile = smoothstep(x, 0.003, 0.025) * (1 - smoothstep(x, 0.025, 0.052))
      * (1 - smoothstep(Math.abs(y - face.mouth), 0.004, 0.023));
    p.setY(i, y + front * (0.007 * browLift + 0.0019 * lid + 0.003 * smile));
  }
  g.setAttribute('position', p);

  // The GLBs share a single young shape. Lower the eye line (including the
  // eyeballs and lashes), fill the cheeks and shorten the lower face most
  // in infancy. Always start from the same rest pose when aging up or down.
  const rest = p.clone();
  return (stage) => {
    const k = stage === 'baby' ? 1 : stage === 'toddler' ? 0.78 : stage === 'child' ? 0.48 : stage === 'teen' ? 0.13 : 0;
    for (let i = 0; i < p.count; i++) {
      const x = rest.getX(i), y = rest.getY(i), z = rest.getZ(i);
      const ax = Math.abs(x), dy = y - face.eye;
      const front = (eyes || brow ? 1 : smoothstep(z, 0.005, 0.057)) * k;
      const cheek = smoothstep(ax, 0.012, 0.061) * (1 - smoothstep(ax, 0.084, 0.107))
        * (1 - smoothstep(Math.abs(dy + 0.067), 0.008, 0.099));
      const nose = (1 - smoothstep(ax, 0.008, 0.027)) * (1 - smoothstep(Math.abs(dy + 0.043), 0.009, 0.031));
      const eyeLine = 1 - smoothstep(Math.abs(dy), 0.018, 0.124);
      const chin = smoothstep(-dy, 0.059, 0.115);
      // The eyebrow and lash islands share a material. Fit the brow to a
      // low, rounded arch in the final young shape, avoiding the lash line.
      const offset = young?.getY(i) ?? 0;
      const isArch = brow && (source.getY(i) + offset > face.eye + 0.008 || ax < 0.016);
      if (isArch) {
        const t = (ax - 0.035) / 0.028;
        const center = face.eye + 0.026 - 0.005 * t * t;
        const lifted = y + offset;
        const amount = Math.min(1, k * 1.65);
        const target = center + (lifted - center) * (body.frame === 'a' ? 0.43 : 0.63);
        p.setXYZ(i, x, y + amount * (target - lifted) - 0.015*k, z + 0.0025 * amount);
        continue;
      }
      const smile = smoothstep(ax, 0.005, 0.026) * (1 - smoothstep(ax, 0.028, 0.05))
        * (1 - smoothstep(Math.abs(y - face.mouth), 0.002, 0.024));
      const lid = (1 - smoothstep(Math.abs(ax - face.center), 0.005, 0.025))
        * (1 - smoothstep(Math.abs(dy), 0.006, 0.02));
      // Spread the roundness along the lower jaw, keeping the temple
      // and the hairline in place. Blend out towards the neck seam.
      const jaw = smoothstep(-dy, 0.05, 0.119) * (1 - smoothstep(ax, 0.062, 0.10));
      const lip = (1 - smoothstep(ax, 0.013, 0.044))
        * (1 - smoothstep(Math.abs(y - face.mouth), 0.006, 0.027));
      p.setXYZ(i, x * (1 + front * (0.019 * cheek + 0.26 * jaw - 0.09 * lip)),
        y + front * (0.008 * chin - 0.014 * eyeLine + 0.0012 * smile + dy * 0.26 * lid),
        z + front * (0.003 * cheek - 0.009 * nose - 0.004 * chin - 0.001 * lip));
    }
    p.needsUpdate = true;
  };
}

/** HairDeck cards have lengthwise UVs and vertex colours. Break up broad flat locks
 * with a soft sheen and fine strands, fading them out below pixel resolution. */
export function shadeLocks(mat: THREE.Material): void {
  mat.onBeforeCompile = (shader) => {
    shader.vertexShader = 'varying vec2 vLockUv;\n' + shader.vertexShader.replace(
      '#include <uv_vertex>', '#include <uv_vertex>\n  vLockUv = uv;',
    );
    shader.fragmentShader = 'varying vec2 vLockUv;\n' + shader.fragmentShader.replace(
      '#include <color_fragment>', `#include <color_fragment>
      float strand = vLockUv.x + 0.02 * sin(vLockUv.y * 6.28);
      float detail = 1.0 - smoothstep(0.025, 0.09, fwidth(strand));
      float sheen = 1.0 - smoothstep(0.0, 0.24, abs(vLockUv.y - 0.57));
      float fibers = 0.12 * sin(strand * 37.7) + 0.08 * sin(strand * 81.68);
      diffuseColor.rgb *= 0.88 + 0.28 * sheen + detail * fibers;
      diffuseColor.rgb += 0.009 * sheen;`,
    );
  };
  mat.customProgramCacheKey = () => 'modular-hair-cards';
}
