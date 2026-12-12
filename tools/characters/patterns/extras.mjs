import { intervals, mix, Pattern, ramp, round, sample, tau, torsoBones } from './mesh.mjs';
import { torso } from './shirt.mjs';

export const accessories = new Set([
  'scarf', 'tie', 'bow_tie', 'belt_wide', 'belt_leather', 'backpack', 'crossbody_bag', 'fanny_pack',
]);

// Sweep a rounded section through the guide rows. The guide stores the
// centre and both radii, followed by the distance to the finished edge.
function sweep(mesh, s, rows, power = .45, steps = 24) {
  let prev;
  for (const [x, y, z, width, depth, edge = 500] of rows) {
    const row = [];
    for (let i = 0; i < steps; i++) {
      const t = tau * i / steps;
      const p = [x + width * round(Math.sin(t), power), y, z + depth * round(Math.cos(t), power)];
      row.push(mesh.vertex(p, torsoBones(s.f, ...p), 7, edge, 500, width - Math.abs(p[0] - x)));
    }
    if (prev) mesh.strip(prev, row);
    prev = row;
  }
}

// Small rounded boxes with closed faces for pockets, buckles and knots.
function block(mesh, s, x, y, z, w, h, d, radius = .32) {
  const rows = [-1, -.97, -.8, .8, .97, 1].map(t => {
    const k = Math.abs(t) === 1 ? .02 : Math.abs(t) > .9 ? .91 : 1;
    return [x, y + h*t, z, w*k, d*k, (1-Math.abs(t))*h];
  });
  sweep(mesh, s, rows, radius);
}

function front(s, x, y, gap = 24) {
  const [w, b, d] = torso(s, y);
  const c = Math.sqrt(Math.max(0, 1 - (x/(w+gap))**2));
  return mix(b-gap, d+gap, .5+.5*c);
}

function belt(mesh, s, y, h, inset = 0) {
  const radius = 30 + inset;
  sweep(mesh, s, [-1,-.89,-.68,.68,.89,1].map(t => {
    const level = y+t*h;
    const [w,b,d] = torso(s,level);
    const r = radius - (Math.abs(t) === 1 ? 3 : 0);
    return [0, level, (b+d)/2, w+r, (d-b)/2+r, h*(1-Math.abs(t))];
  }), .9, 52);
}

function buckle(detail, s, y, h, z) {
  for (const side of [-1,1]) {
    block(detail,s,side*33,y,z,4,h,4);
    block(detail,s,0,y+side*h,z,37,4,4);
  }
  block(detail,s,13,y,z+3,21,3,3);
}

function scarf(main, s) {
  const y = s.f ? 1483 : 1547;
  // Overlapping turns fall forward from the nape.
  for (const sign of [-1,1]) {
    let prev;
    for (let j = 0; j <= 14; j++) {
      const a = j / 14 * tau;
      const row = [];
      for (let i = 0; i < 48; i++) {
        const t = tau*i/48, c = Math.cos(t);
        const w = (s.f ? 104 : 118) + 32*Math.cos(a) + 9*s.weight;
        const p = [
          w*Math.sin(t),
          y + sign*23 + 31*Math.sin(a) - 48*Math.max(0,c) + sign*16*Math.sin(t),
          -31 + (w+22)*c + Math.max(0,c)*13,
        ];
        row.push(main.vertex(p,torsoBones(s.f,...p),7,500));
      }
      if (prev) main.strip(prev,row);
      prev = row;
    }
  }
  for (const sign of [-1,1]) {
    const end = y - (sign === 1 ? 293 : 227);
    const rows = intervals(end,y-31,17).map(level => {
      const x = sign*(43 + 22*ramp(y,end,level));
      const z = front(s,x,level,38) + 7*Math.cos(level*.032);
      return [x,level,z,41,9,level-end];
    });
    sweep(main,s,rows);
  }
}

function tie(main,s,bow) {
  const y = s.f ? 1447 : 1503;
  const z = front(s,0,y,28);
  let prev;
  for (const d of [-11, -7, 7, 11]) {
    const row = [];
    for (let i=0; i<40; i++) {
      const t = tau*i/40;
      const front = Math.max(0,Math.cos(t));
      const p = [
        Math.sin(t)*((s.f ? 77 : 87) + 7*s.weight),
        y + d + 45*(1-front),
        -48 + Math.cos(t)*(Math.cos(t)>0 ? z+41 : s.f ? 86 : 100),
      ];
      row.push(main.vertex(p,torsoBones(s.f,...p),7,500));
    }
    if (prev) main.strip(prev,row);
    prev=row;
  }
  if (bow) {
    for (const side of [-1,1]) {
      sweep(main,s,[-1,-.82,-.42,0,.42,.82,1].map(t=>[
        side*(32+14*Math.abs(t)), y+29*t, z-4,
        24-19*Math.abs(t)**1.4, 12-6*t*t,
      ]),.57);
    }
    block(main,s,0,y,z+7,15,19,17);
  } else {
    const end = s.f ? 1112 : 1122;
    const rows = [end,end+24,...intervals(end+45,y-12,16)].map(level =>
      [0,level,front(s,0,level,30),sample([[end,1],[end+24,33],[y-45,17],[y,12]],level)[0],5,level-end]);
    sweep(main,s,rows,.37);
    sweep(main,s,[[0,y-24,z+11,12,10],[0,y+11,z+4,25,12],[0,y+17,z,22,10]],.5);
  }
}

function backpack(main,detail,s) {
  const y = s.f ? 1271 : 1324;
  const back = (s.f ? -176 : -209) - s.weight*16;
  block(main,s,0,y,back-36,135,174,67,.44);
  block(detail,s,0,y-54,back-99,112,68,31,.38);
  block(main,s,0,y-8,back-129,103,12,8);
  block(detail,s,0,y+114,back-102,90,8,7);
  for (const side of [-1,1]) {
    const end = s.f ? 1476 : 1539;
    const rows = intervals(1132,end,18).map(level => {
      const x = side*mix(s.f ? 159 : 185,s.f ? 99 : 119,ramp(1132,end,level));
      return [x,level,front(s,x,level,36),21,9,level-1132];
    });
    sweep(detail,s,rows);
    const x = rows.at(-1)[0];
    const loop = intervals(end-107,end,14).map(level => [x,level,mix(back-38,-75,ramp(end-108,end,level)),21,12]);
    sweep(detail,s,loop);
    block(detail,s,x,end,-26,21,11,69);
  }
}

function crossbody(main,detail,s) {
  const end = s.f ? 1480 : 1540;
  const lower = 1028;
  const rows = intervals(lower,end,18).map(level => {
    const x = mix(145,-101,(level-lower)/(end-lower));
    return [x, level, front(s,x,level,35), 16, 5];
  });
  sweep(detail,s,rows);
  const back = intervals(lower,end,22).map(level => {
    const x = mix(155,-101,(level-lower)/(end-lower));
    const [w,b] = torso(s,level);
    return [x,level,b-37+67*(x/w)**2,16,6];
  });
  sweep(detail,s,back);
  block(detail,s,-101,end,-33,17,8,86);
  const x = 138 + 13*s.weight, z = 115 + s.weight*14;
  block(main,s,x,995,z,85,79,36);
  block(detail,s,x,1023,z+33,86,42,10);
  block(main,s,x,985,z+43,13,22,6);
}

export function accessory(s,id) {
  const main = new Pattern(), detail = new Pattern();
  if (id === 'scarf') scarf(main,s);
  else if (id === 'tie' || id === 'bow_tie') tie(main,s,id === 'bow_tie');
  else if (id === 'backpack') backpack(main,detail,s);
  else if (id === 'crossbody_bag') crossbody(main,detail,s);
  else if (id === 'fanny_pack') {
    belt(detail,s,1056,17,6);
    const z = front(s,0,1056,36);
    block(main,s,0,1042,z,113,55,43,.56);
    block(detail,s,0,1058,z+40,93,4,5);
    block(detail,s,64,1046,z+44,6,16,4);
  } else {
    const wide = id === 'belt_wide';
    const y = wide ? 1106 : 1060;
    const h = wide ? 34 : 19;
    belt(main,s,y,h);
    buckle(detail,s,y,h,front(s,0,y,37));
  }
  return { main, detail };
}
