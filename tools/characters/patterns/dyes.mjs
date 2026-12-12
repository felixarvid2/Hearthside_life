// Initial swatches only. Keep the entire original palette and leave
// explicit colours in saves and outfit presets alone.
const dyes = {
  '#2e646f': 'polo_like jumpsuit dress_sheath backpack',
  '#36654f': 'cardigan parka henley',
  '#be7743': 'sweater_v tee_elbow skirt_flared',
  '#b04859': 'rugby_top blouse_square dress_wrap',
  '#87506a': 'dress_off_shoulder off_shoulder_long wrap_top',
  '#3d5374': 'blazer jacket_open jeans_low_rise tie',
  '#99b4c7': 'blouse_long denim_jacket sundress skirt_mini',
  '#37425a': 'joggers dress_long_sleeve',
  '#deae42': 'raincoat sweatshirt tee_cap',
  '#8a9e7b': 'tunic tee_square tank_scoop skirt_tiered',
  '#833b4a': 'gown shacket skirt_aline scarf bow_tie',
  '#765998': 'cocktail_dress hoodie_crop',
  '#a56c4a': 'jumpsuit_sleeve trench_coat',
  '#53668b': 'hoodie_up windbreaker dress_shirt',
  '#ceaac4': 'nightgown peplum_top sweater_crop',
  '#487c80': 'dress_maxi kimono_jacket',
  '#596981': 'puffer_vest track_pants',
  '#934147': 'puffer',
  '#c56d51': 'dress_mini tee_v skirt_maxi',
  '#9c5342': 'cardigan_long',
  '#50627c': 'waistcoat chinos',
  '#385477': 'skirt_midi',
};
const byId = new Map(Object.entries(dyes).flatMap(([color, list]) => list.split(' ').map(id => [id, color])));
export function setDye(g) {
  const chosen = byId.get(g.id);
  if (!chosen) return;
  const main = g.colorRegions.find(r => r.id === 'main');
  main.default = chosen;
  main.palette = [...new Set([chosen, ...main.palette])];
}
