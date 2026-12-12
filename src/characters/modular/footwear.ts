// The shoe pattern measures across the last from its centre, so laces
// and stitching stay centred even as the heel narrows and the toe flexes.
const laces = `
  float across = abs(vSeam.w);
  float run = yCut-vCut.z*0.68;
  float tongue = across-0.028-0.054*run;
  if (vCut.z>-0.042 && run>0.013 && vSeam.y>0.006) {
    cloth *= 1.0-0.24*inside(tongue)-0.25*stitch(tongue,0.0026);
    float holes = mod(run-0.020,0.023)-0.0115;
    cloth = brass(cloth,vec2(tongue,holes),0.0055,metal);
    float lace = abs(mod(run-0.020+tongue*0.31,0.023)-0.0115);
    float cord = max(tongue,lace-0.0045);
    cloth = mix(cloth,ink,inside(cord-0.002));
    cloth = mix(cloth,cordColor,inside(cord));
  }
  float cap = vCut.z-0.102+across*0.51;
  cloth *= 1.0-0.34*stitch(cap,0.0028);
  cloth += 0.044*stitch(cap-0.006,0.0015);
`;
const cuff = `
  cloth = mix(cloth,ink,inside(vSeam.y-0.019));
  cloth += 0.056*stitch(vSeam.y-0.014,0.002);
`;
const sports = `
  vec3 trim = vec3(0.055,0.116,0.194);
  vec3 cordColor = vec3(0.93,0.91,0.85);
  vec3 metal = vec3(0.55,0.52,0.48);
  ${laces}
  float quarter = vCut.z+0.096 - yCut*0.23;
  cloth = mix(cloth,trim,inside(quarter));
  cloth *= 1.0-0.27*stitch(quarter,0.002);
  if (across>0.035) {
    float wave = yCut-0.034 - max(-vCut.z-0.010,0.0)*0.45;
    float mark = max(abs(vCut.z+0.025)-0.065,abs(wave)-0.008);
    cloth = mix(cloth,trim,inside(mark));
    cloth = mix(cloth,cream,stitch(mark-0.003,0.002));
  }
`;
const loafer = `
  float moc = min(0.049-abs(vSeam.w),0.111-vCut.z-0.32*abs(vSeam.w));
  if (vCut.z>0.001) {
    cloth *= 1.0-0.37*stitch(moc,0.004);
    cloth = mix(cloth,cream,0.58*stitch(moc-0.004,0.0017));
  }
  cloth *= 1.0-0.39*inside(abs(vCut.z-0.043)-0.013);
  if (yCut>0.038) {
    float buckle = max(abs(vSeam.w)-0.019,abs(vCut.z-0.043)-0.009);
    cloth = mix(cloth,gold,stitch(buckle,0.003));
  }`;
export const footwear: Record<string, string> = {
  sneaker: sports + cuff,
  runner: sports + `
    if (vCut.z>0.078) cloth *= 0.94+0.11*yarn(vSeam.w*98.0)*yarn(vCut.z*106.0);
    cloth = mix(cloth,ink,inside(vSeam.y-0.019));`,
  oxford: `
    vec3 cordColor = ink, metal = ink;
    ${laces}`,
  hiker: `
    vec3 cordColor = mix(cream,gold,0.47), metal = gold;
    ${laces}
    ${cuff}
    cloth = mix(cloth,ink,inside(0.107-vCut.z));`,
  country: `
    ${cuff}
    float point = yCut-0.18-abs(vSeam.w)*0.71;
    cloth = mix(cloth,cream,0.62*stitch(abs(point)-0.012,0.0025));
    cloth *= 1.0-0.22*inside(-point);`,
  elastic: `
    float panel = max(abs(vCut.z+0.086)-0.032,0.079-yCut);
    cloth = mix(cloth,ink*(1.0+0.26*yarn(vCut.z*165.0)),inside(panel));
    cloth *= 1.0-0.34*stitch(panel-0.005,0.002);
    ${cuff}`,
  leatherBoot: `
    ${cuff}
    float band = abs(yCut-0.122)-0.013;
    cloth *= 1.0-0.49*inside(band)-0.4*stitch(band,0.0023);
    if (vSeam.w>0.025) {
      float buckle = max(band,abs(vCut.z+0.069)-0.021);
      cloth = mix(cloth,gold,stitch(buckle,0.004));
    }`,
  wellies: cuff + `
    cloth = mix(cloth,cream,stitch(vSeam.y-0.029,0.005));
    cloth = mix(cloth,ink,0.56*inside(yCut-0.032));`,
  snow: `
    cloth = mix(cloth,cream,inside(vSeam.y-0.044));
    float quilt = abs(fract(yCut*21.0)-0.5);
    cloth *= 1.0 - 0.42*inside(quilt-0.061);`,
  loafer,
  slipOn: `
    cloth *= 1.0 - 0.39*inside(vSeam.y-0.009);
    cloth = mix(cloth,cream,stitch(vSeam.y-0.009,0.002));`,
  bands: `
    cloth *= 1.0 - 0.28*inside(vSeam.y-0.006);
    if (vSeam.w>0.028) cloth = brass(cloth,vec2(vCut.z+0.071,yCut-0.078),0.009,gold);`,
};
