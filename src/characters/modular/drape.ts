import type * as THREE from 'three';

// A straight skirt rotates too far up when the thigh approaches horizontal.
// Read the same joint matrices as the skinning shader. The front panel gets
// more reach over a raised knee and falls down again below the kneecap.
export function drapeCorrection(skeleton: THREE.Skeleton): string {
  const joint = (name: string) => skeleton.bones.findIndex((b) => b.name === name);
  const hip = joint('pelvis'), left = joint('thigh_l'), right = joint('thigh_r');
  if (Math.min(hip, left, right) < 0) return '';
  return `
    #ifdef USE_SKINNING
    if (position.y < 1.045 && (_seam.x < 0.1 || abs(_seam.x - 3.0) < 0.1)) {
      mat4 frame = bindMatrixInverse * getBoneMatrix(${hip}.0) * bindMatrix;
      vec3 forward = normalize(frame[2].xyz);
      vec3 up = normalize(frame[1].xyz);
      vec3 l = -(bindMatrixInverse * getBoneMatrix(${left}.0) * bindMatrix)[1].xyz;
      vec3 r = -(bindMatrixInverse * getBoneMatrix(${right}.0) * bindMatrix)[1].xyz;
      float leftStep = smoothstep(0.10, 0.95, dot(normalize(l), forward));
      float rightStep = smoothstep(0.10, 0.95, dot(normalize(r), forward));
      float side = smoothstep(-0.15, 0.15, position.x);
      float lift = mix(rightStep, leftStep, side);
      float lap = smoothstep(-0.10, 0.12, vCut.z);
      float size = mix(length(r), length(l), side);
      float reach = (1.0 - smoothstep(0.78, 1.045, position.y)) * lift;
      transformed += size * reach * lap * (forward * 0.13 - up * 0.09);

      // With both thighs raised the hem rests over the lap. Turn the
      // lower part down past the knee instead of sending it straight out.
      float seated = min(leftStep, rightStep);
      // A slight stagger in the resting stance should not turn into
      // an asymmetric cut. Preserve the rise of the hem on longer steps.
      vec3 hanging = (frame * vec4(vCut.x,position.y,vCut.z,1.0)).xyz;
      float settle = 1.0 - smoothstep(0.27,0.64,max(leftStep,rightStep));
      transformed += up * dot(hanging-transformed,up) * settle * 0.67
        * (1.0 - smoothstep(0.77,1.03,position.y));
      if (seated > 0.0) {
        float drop = 0.95 - position.y;
        float knee = smoothstep(0.29, 0.47, drop);
        float wrap = smoothstep(-0.141, 0.085, vCut.z) * 2.0 - 1.0;
        float lengthwise = mix(0.005 + drop * 1.043, 0.421, knee);
        float height = -max(0.0, drop - 0.377) + wrap * (0.117 - 0.049*knee)
          - 0.053 * smoothstep(0.16, 0.37, abs(vCut.x));
        vec3 hip = (frame * vec4(0.0,0.942,-0.043,1.0)).xyz;
        vec3 rest = hip + frame[0].xyz * (position.x * 1.12 + (vCut.x - position.x) * 0.58)
          + size * (up * height + forward * (lengthwise + vCut.z * mix(0.52,0.32,knee)));
        transformed = mix(transformed, rest, seated * (1.0 - smoothstep(0.86,1.045,position.y)));
      }
    }
    #endif`;
}
