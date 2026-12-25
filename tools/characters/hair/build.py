"""Builds the hairstyles for both bodies: python3 tools/characters/hair/build.py [ids...]   (needs numpy and scipy)

Writes public/assets/characters/modular/hair/<id>__<body>.glb (positions, normals, lock coordinates, shade, joints, and the
keys `hat`, `young` and `face2`) and the hairstyle's manifest entry. The recipes are in styles.py.
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb import Glb, Writer  # noqa: E402
from head import EYE, ROOT, Head, smoothstep, unit  # noqa: E402
from kit import Mesh  # noqa: E402
from styles import STYLES  # noqa: E402

PUB = f"{ROOT}/public/assets/characters/modular"
_heads, _rigs = {}, {}


def rig(body):
    """The skeleton (nodes, skin and inverse binds) as the body file has it."""
    if body not in _rigs:
        g = Glb(f"{PUB}/bodies/{body}.glb"); sk = g.json["skins"][0]
        world = np.linalg.inv(g.read(sk["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)); names = [g.json["nodes"][i]["name"] for i in sk["joints"]]
        _rigs[body] = (g, sk, names, {n: world[i][:3, 3] for i, n in enumerate(names)})
    return _rigs[body]


def keys(head, p):
    """hat: everything above a hat's edge lies on the scalp. young, face2: moves with the skin beneath it."""
    d = unit(p - head.C); R = head.radius(d); h = np.linalg.norm(p - head.C, axis=1) - R
    w = smoothstep(head.eye - 0.002, head.eye + 0.024, p[:, 1])
    hat = (head.C + d * (R + 0.003 + 0.003 * np.clip(h / 0.04, 0, 1))[:, None] - p) * w[:, None] * (h > 0.002)[:, None]
    out = {"hat": hat}
    from scipy.spatial import cKDTree
    ear = (np.abs(head.P[:, 0]) > 0.070) & (np.abs(head.P[:, 1] - head.eye + 0.01) < 0.055) & (np.abs(head.P[:, 2] - head.C[2]) < 0.06)
    P = head.P[~ear]; dist, i = cKDTree(P).query(p, k=20); w = 1 / (dist + 0.012) ** 2; w /= w.sum(1, keepdims=True)
    for k in ("young", "face2"):
        out[k] = (head.keys[k][~ear][i] * w[..., None]).sum(1)
    # a child's shoulders sit right under the chin: what hangs below it is a third shorter
    out["young"][:, 1] += 0.35 * np.maximum(0, head.eye - 0.115 - p[:, 1])
    return out


def skeleton(g, sk):
    """The joints with their parents, without the body's meshes: (nodes, scene roots, skin)."""
    nodes = json.loads(json.dumps(g.json["nodes"]))
    for x in nodes:
        x.pop("mesh", None); x.pop("skin", None)
    # only the joints and their parents; then the hair's own node
    par = {ch: i for i, x in enumerate(nodes) for ch in x.get("children", [])}; keep = set()
    for i in sk["joints"]:
        while i is not None and i not in keep:
            keep.add(i); i = par.get(i)
    order = sorted(keep); new = {o: i for i, o in enumerate(order)}; out = []
    for o in order:
        x = nodes[o]; ch = [new[q] for q in x.get("children", []) if q in new]; x.pop("children", None); x.pop("extras", None)
        if ch:
            x["children"] = ch
        out.append(x)
    roots = [new[o] for o in order if par.get(o) not in keep]
    skin = {"joints": [new[i] for i in sk["joints"]], "name": sk.get("name", "Armature")}
    if "skeleton" in sk and sk["skeleton"] in new:
        skin["skeleton"] = new[sk["skeleton"]]
    return out, roots, skin


def attempt(job):
    try:
        return build(job)
    except Exception as e:  # one broken recipe must not hide the others
        import traceback
        return job[0], job[1], None, f"{type(e).__name__}: {e} @ {[(x.name, x.lineno) for x in traceback.extract_tb(e.__traceback__)][-3:]}"


def build(job):
    hid, body = job
    head = _heads.setdefault(body, None) or Head(body); _heads[body] = head
    m = Mesh(); STYLES[hid](m, head); p, n, uv, c, f = m.done()
    g, sk, names, at = rig(body); Hy, Ny = at["Head"][1], at["neck_01"][1]
    t = np.clip((Hy - p[:, 1]) / max(0.02, Hy - Ny + 0.08), 0, 1); W = np.stack([1 - t, t * 0.7, t * 0.3, 0 * t], 1).astype(np.float32)
    J = np.tile(np.array([names.index("Head"), names.index("neck_01"), names.index("spine_03"), 0], np.uint8), (len(p), 1)); J[W == 0] = 0
    K = keys(head, p)
    out, roots, skin = skeleton(g, sk)
    out.append({"name": f"Hair_{hid}", "mesh": 0, "skin": 0})
    doc = {"asset": {"version": "2.0", "generator": "Hearthside hair builder"}, "scene": 0, "scenes": [{"name": "Scene", "nodes": roots + [len(out) - 1]}], "nodes": out, "skins": [skin],
           "materials": [{"name": "M_Hair", "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": [0.8, 0.8, 0.8, 1], "metallicFactor": 0, "roughnessFactor": 0.8}}]}
    w = Writer(doc); col = np.clip(np.stack([c ** 2.2] * 3 + [np.ones_like(c)], 1) * 65535, 0, 65535).round().astype(np.uint16)
    at_ = {"POSITION": w.add(p.astype(np.float32), "VEC3", 34962, True), "NORMAL": w.add(n.astype(np.float32), "VEC3", 34962), "TEXCOORD_0": w.add(uv.astype(np.float32), "VEC2", 34962),
           "COLOR_0": w.add(col, "VEC4", 34962, normalized=True), "JOINTS_0": w.add(J, "VEC4", 34962), "WEIGHTS_0": w.add(W, "VEC4", 34962)}
    idx = w.add(f.astype(np.uint16 if len(p) < 65535 else np.uint32).reshape(-1, 1), "SCALAR", 34963)
    targets = [{"POSITION": w.add(K[k].astype(np.float32), "VEC3", 34962, True)} for k in ("hat", "young", "face2")]
    skin["inverseBindMatrices"] = w.add(g.read(sk["inverseBindMatrices"]).astype(np.float32), "MAT4")
    doc["meshes"] = [{"name": f"Hair_{hid}", "primitives": [{"attributes": at_, "indices": idx, "material": 0, "targets": targets}], "weights": [0, 0, 0], "extras": {"targetNames": ["hat", "young", "face2"]}}]
    w.save(f"{PUB}/hair/{hid}__{body}.glb")
    return hid, body, len(f), len(p)


def main():
    ids = sys.argv[1:] or list(STYLES)
    unknown = [i for i in ids if i not in STYLES]
    if unknown:
        sys.exit(f"no recipe for {unknown}")
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        res = list(pool.map(attempt, [(i, b) for b in EYE for i in ids]))
    path = f"{PUB}/manifest.json"; man = json.load(open(path)); tris = {}
    failed = [r for r in res if r[2] is None]
    for r in failed:
        print("FAILED", r[0], r[1], r[3])
    for hid, _, t, _ in (r for r in res if r[2] is not None):
        tris[hid] = max(tris.get(hid, 0), t)
    for h in man["hairstyles"]:
        if h["id"] in tris:
            h["source"] = "tools/characters/hair/styles.py"
            h["license"] = "Hearthside original (modelled by tools/characters/hair on Quaternius CC0 bodies)"
            h["stats"] = {"triangles": tris[h["id"]], "textureBytes": 0}
            h["followsMorphs"] = ["young", "face2"]
    open(path, "w").write(json.dumps(man, indent=1, ensure_ascii=False) + "\n")
    print(" ".join(f"{k}:{v}" for k, v in tris.items()))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
