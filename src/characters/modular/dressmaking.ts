// The same motifs can run from a bodice to a skirt. Use seam distances
// for the borders and bind-space coordinates for details spanning panels.
const sash = `
  if (vSeam.x>1.5 && vSeam.x<3.5) {
    cloth = mix(cloth,ink,inside(vSeam.z-0.045)*0.82);
    cloth = mix(cloth,cream,stitch(vSeam.z-0.039,0.0024)*0.54);
  }
`;

const point = `
  if (vSeam.x>4.5) {
    cloth = mix(cream,diffuseColor.rgb,0.12);
    cloth *= 1.0-0.27*stitch(vSeam.y-0.009,0.0024);
  }`;

const row = `
  if (vCut.z>0.0 && vSeam.x<0.5) {
    cloth *= 1.0-0.19*inside(xCut-0.016)-0.25*stitch(xCut-0.017,0.002);
    cloth = brass(cloth,vec2(vCut.x,mod(yCut+0.009,0.073)-0.0365),0.008,cream);
  }
`;

const border = `
  float edge = min(vSeam.y,vSeam.z);
  float thread = inside(edge-0.052);
  float tooth = abs(fract((vCut.x+vCut.z*0.68)*23.0)-0.5);
  float zig = stitch(edge-0.023-tooth*0.026,0.0038);
  cloth = mix(cloth,ink,0.71*thread);
  cloth = mix(cloth,cream,zig*0.82);
  cloth = mix(cloth,gold,stitch(abs(edge-0.03)-0.023,0.003));
`;

const wrap = `
  if (vCut.z>0.0 && (vSeam.x<0.5 || vSeam.x>2.5)) {
    float panel = vCut.x - 0.53*(1.412-yCut);
    if (vSeam.x>2.5) panel = vCut.x - 0.082 - 0.17*(yCut-1.10);
    cloth *= 1.0-0.12*inside(-panel)-0.34*stitch(panel,0.009);
    cloth += 0.042*stitch(panel+0.008,0.004);
  }
  ${sash}
`;

const sprigs = `
  vec3 coords = laid(7.0);
  coords.x += 0.5*mod(floor(coords.y),2.0);
  vec2 petal = (fract(coords.xy)-0.5)*vec2(coords.z,1.0);
  float stem = abs(petal.x-0.3*petal.y);
  float leaf = length(vec2((petal.y+0.08)*2.1,petal.x+0.115));
  float bud = length(petal-vec2(0.034,0.116));
  cloth = mix(cloth,ink,inside(max(stem-0.016,abs(petal.y)-0.16)));
  cloth = mix(cloth,cream,inside(min(leaf-0.104,bud-0.088))*0.84);
  cloth = mix(cloth,gold,inside(bud-0.044));
`;

export const dressmaking: Record<string, string> = {
  polo: `
    if (vSeam.x<0.5 && vCut.z>0.0) {
      float tab = max(xCut-0.019,1.323-yCut);
      cloth = mix(cloth,cream,inside(tab));
      if (yCut>1.33) cloth = brass(cloth,vec2(xCut,mod(yCut,0.052)-0.026),0.006,ink);
    }
    ${point}`,
  grandad: `
    if (yCut>1.292) { ${row} }
    cloth *= 1.0-0.17*inside(vSeam.y-0.036);`,
  shirt: row + point + sash,
  dress: row + point + sash + `
    if (vSeam.x>2.5 && vSeam.x<3.5 && vCut.z>0.0 && vSeam.z>0.05) {
      cloth *= 1.0-0.24*inside(xCut-0.016);
      cloth = brass(cloth,vec2(vCut.x,mod(yCut+0.009,0.073)-0.0365),0.008,cream);
    }`,
  neat: row + `
    float facing = min(vSeam.y,vSeam.z);
    cloth = mix(cloth,ink,0.46*inside(facing-0.028));
    cloth = mix(cloth,cream,stitch(facing-0.021,0.003));`,
  pocket: `
    if (vCut.z>0.0 && vSeam.x<0.5) {
      vec2 p = vec2(vCut.x-0.089,yCut-1.322);
      float pouch = max(abs(p.x)-0.051,max(p.y-0.044,-p.y-0.061+0.42*abs(p.x)));
      cloth *= 1.0-0.15*inside(pouch)-0.24*stitch(pouch,0.003);
      cloth = mix(cloth,cream,inside(pouch)*inside(0.03-p.y));
      cloth = mix(cloth,ink,inside(pouch)*inside(abs(p.y-0.022)-0.007));
    }`,
  tennis: `
    float welt = min(vSeam.z,vSeam.y);
    cloth = mix(cloth,ink,inside(welt-0.042));
    cloth = mix(cloth,cream,stitch(welt-0.025,0.005)+stitch(welt-0.012,0.002));
    cloth *= 1.0+0.07*yarn(vCut.x*71.0)*inside(welt-0.046);`,
  contrast: `
    float trim = min(vSeam.z,vSeam.y);
    cloth = mix(cloth,ink,inside(trim-0.031)*0.65);
    cloth = mix(cloth,cream,stitch(trim-0.022,0.003));`,
  rose: sprigs + sash,
  embroidered: border,
  wrap,
  printWrap: sprigs + wrap,
  linen: `
    if (vSeam.x>1.5) {
      float hem = vSeam.y;
      cloth = mix(cloth,cream,0.77*inside(abs(hem-0.059)-0.016));
      cloth = mix(cloth,ink,0.86*stitch(abs(hem-0.059)-0.029,0.005));
    }
    ${sash}`,
  tiers: `
    float ruffle = abs(fract((vSeam.y/0.722)*3.0)-0.5);
    cloth *= 1.0-0.29*inside(0.423-ruffle);
    cloth = mix(cloth,cream,0.67*stitch(ruffle-0.405,0.015));
    ${sash}`,
  evening: `
    ${sash}
    float border = min(vSeam.z,vSeam.y);
    cloth = mix(cloth,gold,stitch(border-0.009,0.0031)*0.84);
    if (vSeam.x>2.5) {
      float gem = length(vec2(xCut,vSeam.z-0.024));
      if (vCut.z>0.0) {
        cloth = mix(cloth,gold,inside(gem-0.016));
        cloth = mix(cloth,cream,inside(gem-0.009));
      }
      float taper = abs(sin(47.0*(vCut.x+0.35*vCut.z)));
      cloth = mix(cloth,gold,0.65*stitch(vSeam.y-0.043-0.014*taper,0.0025));
    }`,
  belted: `
    ${sash}
    if (vSeam.x>1.5 && vCut.z>0.0) {
      float buckle = max(xCut-0.033,abs(vSeam.z-0.023)-0.019);
      cloth = mix(cloth,gold,stitch(buckle,0.004));
    }`,
};
