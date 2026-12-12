import { footwear } from './footwear';
import { dressmaking } from './dressmaking';
import { outerwear } from './outerwear';

// Details follow the cutter's panel coordinates, in metres. Only the
// selected design is included in a material's program. Share it across
// related pieces, including all their swatches.
const finishes: Record<string, string> = {
  muffler: 'scarf',
  tie: 'tie',
  sneaker: 'sneakers_high sneakers_low platform_sneakers',
  runner: 'running_shoes',
  oxford: 'oxfords',
  hiker: 'hiking_boots work_boots',
  country: 'cowboy_boots',
  elastic: 'chelsea_boots',
  leatherBoot: 'ankle_boots knee_boots',
  wellies: 'rain_boots',
  snow: 'snow_boots',
  loafer: 'loafers moccasins',
  slipOn: 'ballet_flats court_shoes clogs espadrilles mules slippers',
  bands: 'sandals slides flip_flops',
  polo: 'polo_like rugby_top',
  grandad: 'henley',
  shirt: 'blouse_long boilersuit',
  dress: 'dress_shirt',
  neat: 'blouse_v blouse_square',
  pocket: 'tee_elbow tee_v',
  tennis: 'sweater_v sweater_crop',
  contrast: 'tank_racer tank_crop three_quarter_top sport_bra_top',
  rose: 'peplum_top dress_off_shoulder nightgown',
  embroidered: 'kaftan kimono_jacket tunic',
  wrap: 'wrap_top',
  printWrap: 'dress_wrap',
  evening: 'gown cocktail_dress dress_slip',
  linen: 'dress_maxi skirt_maxi skirt_flared',
  tiers: 'skirt_tiered',
  belted: 'dress_mini dress_sheath dress_long_sleeve jumpsuit jumpsuit_sleeve',
  moto: 'jacket_open',
  tailored: 'blazer',
  trench: 'trench_coat',
  cardigan: 'cardigan cardigan_long',
  trucker: 'denim_jacket vest_open shacket',
  quilted: 'puffer puffer_vest',
  wind: 'windbreaker',
  flight: 'bomber raincoat',
  parka: 'parka',
  varsity: 'college_jacket quilt_vest',
  waistcoat: 'waistcoat',
  jeans: 'jeans_flared jeans_low_rise jeans_straight jeans_slim shorts_mid shorts_short hot_pants skirt_mini',
  slacks: 'bermuda capri chinos culottes trousers_high trousers_straight trousers_wide skirt_pencil',
  fleece: 'sweatpants joggers',
  track: 'track_pants leggings bike_shorts skort',
  utility: 'cargo_shorts trail_cargos',
  bib: 'overalls dungaree_shorts pinafore_dress',
  romper: 'romper',
};

const byId = new Map<string, string>();
for (const [key, ids] of Object.entries(finishes)) {
  for (const id of ids.split(' ')) byId.set(id, key);
}
export function finishFor(id: string): string {
  return byId.get(id) ?? '';
}

// A double needle line and a recessed centre, with coverage falling off
// for sub-pixel stitching. "brass" is a small rounded rivet or button.
export const notions = `
  float stitch(float d, float r) {
    return inside(abs(d)-r) * min(1.0,2.4*r/max(fwidth(d),0.0001));
  }
  vec3 brass(vec3 base, vec2 p, float r, vec3 tint) {
    float dist = length(p);
    vec3 shaded = mix(base,vec3(0.026,0.016,0.009),inside(dist-r-0.003)*0.82);
    vec3 cap = tint*(0.78+0.32*clamp(p.y/r,-1.0,1.0));
    cap += 0.29*inside(length(p-vec2(-0.26,0.39)*r)-0.30*r);
    return mix(shaded,cap,inside(dist-r));
  }
`;

const waist = `
  float band = vSeam.z;
  float sideSeam = abs(vSeam.w);
  float outsideLeg = smoothstep(0.13,0.17,xCut)*step(vSeam.x,2.5);
  float loops = min(abs(xCut-0.075),abs(xCut-0.162));
  cloth *= 1.0 - 0.22*inside(band-0.041) - 0.27*stitch(band-0.042,0.0025);
  cloth *= 1.0 - 0.17*stitch(sideSeam,0.0035)*outsideLeg;
  if (vCut.z>0.0 && band<0.24) {
    float fly = max(abs(vCut.x-0.011)-0.019,band-0.157+0.65*max(0.0,vCut.x-0.014));
    cloth *= 1.0-0.28*stitch(fly,0.0022)*inside(0.041-band);
    cloth = brass(cloth,vec2(vCut.x,band-0.023),0.009,metal);
  }
  if (band<0.07) {
    float tab = max(loops-0.011,band-0.054);
    cloth *= 1.0+0.24*inside(tab)-0.39*stitch(tab,0.0028);
  }
`;

const denim = `
  vec3 metal = vec3(0.73,0.41,0.15);
  vec3 tan = mix(metal,cream,0.29);
  ${waist}
  float lock = stitch(band-0.037,0.0016) + stitch(vSeam.y-0.016,0.0019);
  lock += stitch(sideSeam-0.006,0.0017)*outsideLeg;
  if (band>0.04 && band<0.3) {
    if (vCut.z>0.0) {
      // Scooped front opening and its two copper rivets.
      float scoop = length(vec2(xCut-0.194,(band-0.036)*1.13))-0.106;
      cloth *= 1.0 - 0.19*inside(scoop) - 0.27*stitch(scoop,0.004);
      lock += stitch(abs(scoop-0.011)-0.004,0.0016);
      cloth = brass(cloth,vec2(xCut-0.092,band-0.062),0.0066,metal);
      cloth = brass(cloth,vec2(xCut-0.168,band-0.131),0.0066,metal);
    } else {
      float yoke = band - 0.104 + 0.23*xCut;
      float u = abs(xCut-0.102);
      float v = band + 0.17*xCut;
      float pocketEdge = max(u-0.059,max(0.127-v,v-0.254+u*0.49));
      cloth *= 1.0 - 0.31*stitch(yoke,0.003) - 0.12*inside(pocketEdge) - 0.39*stitch(pocketEdge,0.0035);
      lock += stitch(yoke-0.007,0.0015)+stitch(pocketEdge+0.007,0.0018);
      lock += stitch(v-0.181+0.46*u,0.002)*inside(pocketEdge+0.007);
    }
  }
  cloth = mix(cloth,tan,clamp(lock,0.0,1.0)*0.61);
  float wear = length(vec2((xCut-0.117)*14.0,(band-0.44)*4.0));
  cloth = mix(cloth,cream,0.079*exp(-wear*wear)*smoothstep(-0.004,0.055,vCut.z));
  cloth *= 1.0-0.21*inside(vSeam.y-0.019);
`;

const tailored: Record<string, string> = {
  ...outerwear,
  ...footwear,
  ...dressmaking,
  muffler: `
    cloth = mix(cloth,cream,stitch(vSeam.y-0.032,0.008));
    cloth = mix(cloth,gold,stitch(vSeam.y-0.049,0.003));`,
  tie: `
    float band = abs(fract((yCut+vCut.x*0.68)*12.0)-0.5);
    cloth = mix(cloth,cream,inside(band-0.075)*0.82);`,
  jeans: denim,
  slacks: `
    vec3 metal = mix(cream,ink,0.64);
    ${waist}
    if (vCut.z>0.0) {
      float slash = abs(xCut-0.117-0.42*(band-0.048));
      cloth *= 1.0 - 0.56*stitch(slash,0.0045)*inside(abs(band-0.105)-0.059);
      float crease = xCut - 0.122;
      cloth *= 1.0 + 0.17*stitch(crease,0.004)-0.18*stitch(crease-0.007,0.004);
    } else {
      float welt = max(abs(xCut-0.102)-0.058,abs(band-0.135)-0.012);
      cloth *= 1.0-0.52*inside(welt);
    }`,
  fleece: `
    float elastic = min(vSeam.y,vSeam.z);
    cloth *= 1.0-inside(elastic-0.05)*(0.27+0.08*yarn(xCut*135.0));
    if (vCut.z>0.0) {
      float tie = xCut-0.026-0.007*sin(vSeam.z*45.0);
      float lengthToTip = vSeam.z-0.115-0.015*sign(vCut.x);
      float cord = max(abs(tie)-0.004,max(0.025-vSeam.z,lengthToTip));
      cloth = mix(cloth,cream,inside(cord));
      cloth = brass(cloth,vec2(tie,vSeam.z-0.025),0.007,ink);
      cloth = brass(cloth,vec2(tie,lengthToTip),0.0056,cream);
      cloth *= 1.0-0.41*stitch(xCut-0.118-vSeam.z*0.39,0.006)*inside(abs(vSeam.z-0.117)-0.056);
    }`,
  track: `
    float stripe = abs(abs(vSeam.w)-0.019)-0.007;
    if (vSeam.x>2.5) stripe = abs(vSeam.y-0.034)-0.008;
    cloth = mix(cloth,cream,inside(stripe)*smoothstep(0.114,0.155,xCut));
    cloth *= 1.0-0.38*inside(vSeam.z-0.053);`,
  utility: `
    vec3 metal = mix(gold,ink,0.68);
    ${waist}
    vec2 p = vec2(vSeam.w, vSeam.z-0.373);
    float edge = max(abs(p.x)-0.098,abs(p.y)-0.103);
    if (xCut>0.124) {
      cloth *= 1.0-0.17*inside(edge)-0.36*stitch(edge,0.004);
      cloth *= 1.0+0.16*inside(abs(p.x)-0.021)*inside(edge);
      float flap = max(abs(p.x)-0.104,abs(p.y+0.084)-0.029);
      cloth *= 1.0-0.24*inside(flap)-0.33*stitch(flap,0.004);
      cloth = brass(cloth,vec2(p.x,p.y+0.08),0.009,metal);
    }`,
  bib: `
    if (vSeam.x<1.5) {
      float bib = min(max(xCut-0.131,yCut-1.383),abs(xCut-0.087)-0.029);
      bib = min(bib,yCut-1.17);
      if (vSeam.x>0.45) bib=1.0;
      cloth = mix(cream,cloth,inside(bib));
      cloth *= 1.0-0.28*stitch(bib,0.005);
      cloth = mix(cloth,cream,0.56*stitch(bib+0.009,0.002));
      if (vCut.z>0.0) {
        float pocket = max(xCut-0.083,max(yCut-1.316,1.192-yCut+xCut*0.38));
        cloth *= 1.0-0.18*inside(pocket)-0.25*stitch(pocket,0.004);
        cloth = mix(cloth,cream,0.66*stitch(pocket+0.007,0.002));
        cloth = brass(cloth,vec2(xCut-0.087,yCut-1.365),0.012,gold);
      }
    } else {
      ${denim}
    }`,
  romper: `
    float trim = vSeam.x>1.5 ? vSeam.y : vSeam.x>0.5 ? vSeam.y : vSeam.z;
    cloth = mix(cloth,cream,0.81*inside(trim-0.021));`,
};

export function details(key: string): string {
  return tailored[key] ?? '';
}
