// Main material of each catalogue piece. Keep the display name and the
// renderer's finish together. Recolouring changes the dye, never the weave.
const fabrics = {
  cotton: { label: 'Cotton', roughness: 0.84, weave: 'plain' },
  rib: { label: 'Rib knit', roughness: 0.86, weave: 'rib' },
  wool: { label: 'Wool knit', roughness: 0.96, weave: 'knit' },
  woolSuit: { label: 'Wool twill', roughness: 0.83, weave: 'twill' },
  denim: { label: 'Denim', roughness: 0.88, weave: 'denim' },
  linen: { label: 'Linen', roughness: 0.91, weave: 'linen' },
  satin: { label: 'Satin', roughness: 0.52, weave: 'satin' },
  fleece: { label: 'Fleece', roughness: 0.98, weave: 'nap' },
  flannel: { label: 'Flannel', roughness: 0.92, weave: 'nap' },
  canvas: { label: 'Canvas', roughness: 0.87, weave: 'canvas' },
  jersey: { label: 'Stretch jersey', roughness: 0.62, weave: 'plain' },
  nylon: { label: 'Nylon', roughness: 0.46, weave: 'plain' },
  leather: { label: 'Leather', roughness: 0.49, weave: 'grain' },
  rubber: { label: 'Rubber', roughness: 0.64, weave: 'smooth' },
  metal: { label: 'Metal', metalness: 0.58, roughness: 0.28, weave: 'smooth' },
  plastic: { label: 'Acetate', roughness: 0.36, weave: 'smooth' },
  straw: { label: 'Straw', roughness: 0.88, weave: 'canvas' },
  pearl: { label: 'Pearl', roughness: 0.25, weave: 'smooth' },
} as const;

export type Fabric = keyof typeof fabrics;
export type Weave = typeof fabrics[Fabric]['weave'];

export const catalogue: Record<Fabric, string> = {
  cotton: `tshirt_crew tee_v blouse_long henley longsleeve_scoop longsleeve_v peplum_top polo_like raglan_tee
    rugby_top tee_cap tee_crop tee_elbow tee_long tee_scoop tee_square three_quarter_top sunset_tee sailor_blouse
    bermuda capri chinos skirt_aline skirt_flared skirt_tiered trench_coat dress_aline dress_long_sleeve
    dress_shirt dress_tshirt nightgown romper sundress citrus_dress bucket_hat`,
  rib: 'tank_scoop mock_neck off_shoulder_long tank_crew tank_crop tank_v turtleneck headband',
  wool: 'sweater_crew sweater_crop sweater_v cloud_knit cardigan cardigan_long beanie scarf',
  woolSuit: 'trousers_straight trousers_high skirt_midi skirt_pencil pleated_skirt blazer waistcoat college_jacket dress_sheath beret fedora',
  denim: `jeans_flared jeans_low_rise jeans_slim jeans_straight shorts_mid shorts_short hot_pants skirt_mini
    denim_jacket vest_open overalls dungaree_shorts pinafore_dress`,
  linen: 'blouse_square tunic culottes skirt_maxi trousers_wide dress_maxi jumpsuit jumpsuit_sleeve kaftan',
  satin: `blouse_v camisole halter_top off_shoulder_top wrap_top kimono_jacket cocktail_dress dress_mini
    dress_off_shoulder dress_slip dress_wrap gown ballet_flats bow_tie tie`,
  fleece: 'hoodie_pullover hoodie_crop hoodie_up sweatshirt joggers sweatpants slippers',
  flannel: 'shacket star_pyjamas',
  canvas: 'cargo_shorts trail_cargos boilersuit sneakers_high sneakers_low espadrilles platform_sneakers backpack cap_baseball',
  jersey: 'sport_bra_top tank_racer tube_top league_jersey bike_shorts leggings skort bodysuit running_shoes',
  nylon: 'track_pants parka bomber puffer puffer_vest raincoat windbreaker quilt_vest tracksuit snow_boots fanny_pack',
  leather: `jacket_open ankle_boots chelsea_boots clogs court_shoes cowboy_boots hiking_boots knee_boots loafers
    moccasins mules oxfords sandals work_boots crossbody_bag belt_leather belt_wide choker watch_classic`,
  rubber: 'flip_flops rain_boots slides smartwatch',
  metal: 'bangle cuff_bracelet necklace_chain pendant earrings_drop earrings_hoop earrings_stud glasses_round sunglasses_aviator',
  plastic: 'hairband_thin glasses_square reading_glasses sunglasses_wayfarer',
  straw: 'sun_hat',
  pearl: 'pearls',
};

const byId = new Map<string, Fabric>();
for (const key of Object.keys(catalogue) as Fabric[]) {
  for (const id of catalogue[key].split(/\s+/)) byId.set(id, key);
}

export function fabricFor(id: string) {
  return fabrics[byId.get(id) ?? 'cotton'];
}
