"""Small GLB reader and writer for the hair builder (float and integer accessors, one buffer)."""
import json
import struct

import numpy as np

TYPES = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


class Glb:
    def __init__(self, path):
        d = open(path, "rb").read()
        n = struct.unpack("<I", d[12:16])[0]
        self.json = json.loads(d[20:20 + n])
        self.bin = d[20 + n + 8:]

    def read(self, i):
        a = self.json["accessors"][i]; w = WIDTH[a["type"]]; t = TYPES[a["componentType"]]
        out = np.zeros((a["count"], w), t)
        if "bufferView" in a:
            v = self.json["bufferViews"][a["bufferView"]]; at = v.get("byteOffset", 0) + a.get("byteOffset", 0)
            step = v.get("byteStride", 0) or w * t().nbytes
            raw = np.frombuffer(self.bin, np.uint8, count=step * (a["count"] - 1) + w * t().nbytes, offset=at)
            idx = np.arange(a["count"])[:, None] * step + np.arange(w * t().nbytes)
            out = np.frombuffer(raw[idx].tobytes(), t).reshape(a["count"], w).copy()
        if "sparse" in a:
            s = a["sparse"]; bv = self.json["bufferViews"]
            vi = bv[s["indices"]["bufferView"]]; vv = bv[s["values"]["bufferView"]]
            ti = TYPES[s["indices"]["componentType"]]
            ix = np.frombuffer(self.bin, ti, s["count"], vi.get("byteOffset", 0) + s["indices"].get("byteOffset", 0))
            out[ix] = np.frombuffer(self.bin, t, s["count"] * w, vv.get("byteOffset", 0) + s["values"].get("byteOffset", 0)).reshape(-1, w)
        if a.get("normalized") and t is not np.float32:
            out = out.astype(np.float32) / np.iinfo(t).max
        return out


class Writer:
    def __init__(self, doc):
        self.doc = doc; self.doc["accessors"] = []; self.doc["bufferViews"] = []; self.buf = bytearray()

    def add(self, arr, kind, target=None, bounds=False, normalized=False):
        arr = np.ascontiguousarray(arr); code = {v: k for k, v in TYPES.items()}[arr.dtype.type]
        while len(self.buf) % 4:
            self.buf.append(0)
        view = {"buffer": 0, "byteOffset": len(self.buf), "byteLength": arr.nbytes}
        if target:
            view["target"] = target
        self.buf += arr.tobytes(); self.doc["bufferViews"].append(view)
        acc = {"bufferView": len(self.doc["bufferViews"]) - 1, "componentType": code, "count": len(arr), "type": kind}
        if bounds:
            acc["min"] = [float(x) for x in arr.reshape(len(arr), -1).min(0)]; acc["max"] = [float(x) for x in arr.reshape(len(arr), -1).max(0)]
        if normalized:
            acc["normalized"] = True
        self.doc["accessors"].append(acc)
        return len(self.doc["accessors"]) - 1

    def save(self, path):
        while len(self.buf) % 4:
            self.buf.append(0)
        self.doc["buffers"] = [{"byteLength": len(self.buf)}]
        j = json.dumps(self.doc, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(j) + 8 + len(self.buf)))
            f.write(struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(self.buf), 0x004E4942) + bytes(self.buf))
