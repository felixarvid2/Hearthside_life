import * as THREE from 'three';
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
export function softenFace(g: THREE.BufferGeometry, body: BodyPresetDef, material: string): void {
  const face = landmarks.get(body.base ?? body.id);
  if (!face || !g.morphTargetsRelative) return;
  const brow = body.browMaterials?.includes(material);
  if (!brow && !body.skinMaterials.includes(material)) return;
  const p = g.getAttribute('position').clone();
  const { smoothstep } = THREE.MathUtils;
  for (let i = 0; i < p.count; i++) {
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
