// The open-front distance is measured from the actual cut edge. It
// follows the opening on different widths of coat and each body preset.
const zipper = `
  if (vSeam.x<0.5 && vCut.z>0.0) {
    cloth = mix(cloth,ink,inside(xCut-0.017));
    cloth = mix(cloth,cream,stitch(xCut,0.004)*(0.71+0.14*yarn(yCut*134.0)));
    float pull = max(xCut-0.010,abs(yCut-1.397)-0.025);
    cloth = mix(cloth,gold,inside(pull));
    cloth *= 1.0-0.66*inside(pull+0.006);
  }
`;

const slant = `
  if (vSeam.x<0.5 && vCut.z>0.0) {
    vec2 p = vec2(xCut-0.127,yCut-1.151);
    float welt = max(abs(p.x+0.57*p.y)-0.011,abs(p.y)-0.056);
    cloth *= 1.0-0.45*inside(welt)-0.33*stitch(welt-0.003,0.003);
    cloth += 0.045*stitch(welt+0.005,0.0026);
  }
`;

const lapel = `
  if (vSeam.x<0.5 && vCut.z>0.0) {
    float depth = yCut-1.161;
    float tip = 0.27*depth + 0.024;
    float notch = max(0.0,0.031-abs(depth-0.266)*1.69);
    float edge = vSeam.w - tip + notch + 0.29*max(0.0,depth-0.28);
    float flap = max(edge,-depth+0.041);
    cloth = mix(cloth,cloth*1.29+0.024,inside(flap));
    cloth *= 1.0-0.51*stitch(flap,0.007)-0.36*inside(vSeam.w-0.013);
    cloth += 0.024*stitch(flap+0.012,0.002);
  }
`;

const breast = `
  if (vSeam.x<0.5 && vCut.z>0.0) {
    vec2 p = vec2(xCut-0.129,yCut-1.333);
    float edge = max(abs(p.x)-0.057,max(p.y-0.043,-p.y-0.066+abs(p.x)*0.45));
    float flap = max(abs(p.x)-0.062,abs(p.y-0.035-abs(p.x)*0.24)-0.018);
    cloth *= 1.0-0.12*inside(edge)-0.31*stitch(edge,0.004);
    cloth = mix(cloth,cream,0.40*stitch(edge+0.007,0.0016));
    cloth = mix(cloth,ink,0.53*inside(flap));
    cloth = brass(cloth,p-vec2(0.,0.033),0.0075,cream);
  }
`;

const placket = `
  if (vSeam.x<0.5 && vCut.z>0.0) {
    cloth *= 1.0-0.31*inside(vSeam.w-0.03);
    cloth = mix(cloth,cream,0.46*stitch(vSeam.w-0.025,0.0018));
    if (vCut.x>0.0 && yCut<1.46) {
      cloth = brass(cloth,vec2(vSeam.w-0.017,mod(yCut,0.092)-0.046),0.009,cream);
    }
  }
`;

export const outerwear: Record<string, string> = {
  moto: `
    ${lapel}
    ${slant}
    if (vCut.z>0.0 && vSeam.x<0.5) {
      cloth = mix(cloth,cream,stitch(vSeam.w-0.009,0.003)*(0.74+0.14*yarn(yCut*122.0)));
      cloth = brass(cloth,vec2(vSeam.w-0.055,yCut-1.386),0.010,cream);
    }
    if (vSeam.x>0.9) cloth *= 0.82+0.17*yarn(vSeam.y*46.0)*inside(abs(vSeam.y-0.28)-0.068);`,
  tailored: `
    ${lapel}
    if (vCut.z>0.0 && vSeam.x<0.5) {
      float welt = max(abs(xCut-0.12)-0.059,abs(yCut-1.068+0.075*xCut)-0.019);
      cloth *= 1.0-0.33*inside(welt)-0.42*stitch(welt,0.004);
      if (vCut.x>0.0) {
        float pocket = max(abs(xCut-0.148)-0.047,abs(yCut-1.319-xCut*0.14)-0.008);
        cloth *= 1.0-0.53*inside(pocket);
        cloth = brass(cloth,vec2(vSeam.w-0.024,abs(yCut-1.148)-0.046),0.012,cream*0.62);
      }
    }`,
  trench: `
    ${lapel}
    if (vSeam.x<0.5) {
      if (vCut.z>0.0) {
        float opening = max(abs(xCut-0.14+0.56*(yCut-0.958))-0.013,abs(yCut-0.958)-0.078);
        cloth *= 1.0-0.58*inside(opening);
        if (yCut>0.914 && yCut<1.425) {
          cloth = brass(cloth,vec2(vSeam.w-0.052,mod(yCut+0.012,0.116)-0.058),0.014,ink);
        }
      } else {
        float storm = yCut-1.312-0.27*xCut;
        cloth *= 1.0+0.17*inside(-storm)-0.55*stitch(storm,0.006);
      }
      float belt = abs(yCut-1.149)-0.032;
      cloth *= 1.0-0.29*inside(belt)-0.45*stitch(belt,0.004);
      if (vCut.z>0.0 && vCut.x>0.0) {
        float buckle = max(abs(vSeam.w-0.046)-0.032,belt-0.003);
        cloth = mix(cloth,gold,stitch(buckle,0.006));
      }
    } else {
      cloth *= 1.0-0.39*inside(abs(vSeam.y-0.064)-0.024);
    }`,
  cardigan: `
    ${placket}
    if (vCut.z>0.0 && vSeam.x<0.5) {
      float cell = max(abs(xCut-0.123)-0.057,abs(vSeam.y-0.124)-0.067);
      cloth *= 1.0-0.18*inside(cell)-0.26*stitch(cell,0.004);
      cloth *= 1.0-0.19*inside(cell)*inside(0.167-vSeam.y);
    }
    cloth *= 1.0-0.21*inside(vSeam.y-0.054);`,
  trucker: `
    ${placket}
    ${breast}
    cloth *= 1.0-0.24*inside(vSeam.y-0.044);
    float yoke = yCut-1.413-0.14*xCut;
    cloth = mix(cloth,cream,0.56*stitch(abs(yoke)-0.005,0.0019)*step(vSeam.x,0.5));`,
  quilted: `
    float quilt = abs(fract(vSeam.y/0.091)-0.5);
    cloth *= 0.71+0.36*smoothstep(0.0,0.32,quilt)-0.26*stitch(quilt,0.028);
    ${zipper}
    ${slant}`,
  parka: `
    ${zipper}
    if (vSeam.x<0.5 && vCut.z>0.0) {
      vec2 p = vec2(xCut-0.128,yCut-0.985);
      float pouch = max(abs(p.x)-0.074,abs(p.y)-0.092);
      float flap = max(abs(p.x)-0.079,abs(p.y-0.075)-0.029);
      cloth *= 1.0-0.13*inside(pouch)-0.30*stitch(pouch,0.005)-0.27*inside(flap);
      cloth = brass(cloth,p-vec2(0.0,0.077),0.010,ink);
      cloth = brass(cloth,vec2(xCut-0.055,yCut-1.146),0.009,cream);
      cloth *= 1.0-0.21*stitch(yCut-1.145,0.013);
    }
    if (vSeam.x>3.5) cloth = mix(cloth,cream,0.72);`,
  wind: `
    float split = yCut-1.261-0.41*xCut;
    cloth = mix(cloth,ink,inside(-split)*0.77);
    cloth = mix(cloth,cream,stitch(split,0.014));
    ${zipper}
    ${slant}`,
  flight: zipper+slant,
  varsity: slant,
  waistcoat: `
    if (vCut.z>0.0) {
      cloth *= 1.0-0.28*inside(xCut-0.017);
      cloth = brass(cloth,vec2(xCut,mod(yCut,0.071)-0.0355),0.009,cream*0.76);
      float pocket = max(abs(xCut-0.117)-0.052,abs(yCut-1.115-0.113*xCut)-0.009);
      cloth *= 1.0-0.63*inside(pocket);
    }`,
};
