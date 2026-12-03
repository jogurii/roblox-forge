"""Extract every script's Source from a binary Roblox place (.rbxl) into text files.

Usage:   python <skill-dir>/scripts/rbxl_sources.py places/MyPlace.rbxl game-src
         (checkpoint for places without git/Rojo: save_place, extract, then diff -ruN two snapshots for review)
Check:   python <skill-dir>/scripts/rbxl_sources.py --self-test
Prints a short summary (scripts written, total characters). Read-only on the place file.
Needs Python 3.14+ (stdlib compression.zstd); LZ4 chunks use the small decoder below.
"""
import json
import os
import struct
import sys

SCRIPT_CLASSES = {"Script": ".server.luau", "LocalScript": ".client.luau", "ModuleScript": ".luau"}


def lz4_block(src: bytes, size: int) -> bytes:
    out = bytearray()
    i = 0
    while i < len(src):
        token = src[i]; i += 1
        lit = token >> 4
        if lit == 15:
            while True:
                b = src[i]; i += 1; lit += b
                if b != 255:
                    break
        out += src[i:i + lit]; i += lit
        if i >= len(src):
            break
        off = src[i] | (src[i + 1] << 8); i += 2
        ml = token & 15
        if ml == 15:
            while True:
                b = src[i]; i += 1; ml += b
                if b != 255:
                    break
        ml += 4
        start = len(out) - off
        for k in range(ml):
            out.append(out[start + k])
    assert len(out) == size, "lz4 size mismatch"
    return bytes(out)


def decompress(data: bytes, size: int) -> bytes:
    if data[:4] == b"\x28\xb5\x2f\xfd":
        from compression import zstd
        return zstd.decompress(data)
    return lz4_block(data, size)


def chunks(blob: bytes):
    assert blob[:8] == b"<roblox!", "not a binary place file"
    pos = 32
    while pos < len(blob):
        name = blob[pos:pos + 4]
        clen, ulen = struct.unpack_from("<II", blob, pos + 4)
        pos += 16
        if clen == 0:
            data = blob[pos:pos + ulen]; pos += ulen
        else:
            data = decompress(blob[pos:pos + clen], ulen); pos += clen
        yield name, data
        if name == b"END\x00":
            break


def interleaved_i32(buf: bytes, off: int, n: int):
    vals = []
    for k in range(n):
        u = (buf[off + k] << 24) | (buf[off + n + k] << 16) | (buf[off + 2 * n + k] << 8) | buf[off + 3 * n + k]
        vals.append((u >> 1) ^ -(u & 1))
    return vals, off + 4 * n


def refs(buf: bytes, off: int, n: int):
    vals, off = interleaved_i32(buf, off, n)
    acc, out = 0, []
    for v in vals:
        acc += v; out.append(acc)
    return out, off


def read_str(buf: bytes, off: int):
    (n,) = struct.unpack_from("<I", buf, off)
    return buf[off + 4:off + 4 + n], off + 4 + n


def parse(blob: bytes):
    classes = {}          # classId -> (className, [referents])
    cls_of = {}           # referent -> className
    names, sources, parent = {}, {}, {}
    for name, d in chunks(blob):
        if name == b"INST":
            cid, = struct.unpack_from("<I", d, 0)
            cname, off = read_str(d, 4)
            off += 1  # object format
            n, = struct.unpack_from("<I", d, off); off += 4
            ids, _ = refs(d, off, n)
            classes[cid] = (cname.decode(), ids)
            for r in ids:
                cls_of[r] = cname.decode()
        elif name == b"PROP":
            cid, = struct.unpack_from("<I", d, 0)
            pname, off = read_str(d, 4)
            ptype = d[off]; off += 1
            if ptype != 0x01 or pname not in (b"Name", b"Source"):
                continue
            target = names if pname == b"Name" else sources
            for r in classes[cid][1]:
                s, off = read_str(d, off)
                target[r] = s.decode("utf-8", "replace")
        elif name == b"PRNT":
            n, = struct.unpack_from("<I", d, 1)
            kids, off = refs(d, 5, n)
            pars, _ = refs(d, off, n)
            parent.update(zip(kids, pars))
    return cls_of, names, sources, parent


def full_path(r, names, parent):
    parts = []
    while r is not None and r >= 0:
        parts.append(names.get(r, "?"))
        r = parent.get(r, -1)
    return ".".join(reversed(parts))


def extract(place: str, out_dir: str) -> dict:
    blob = open(place, "rb").read()
    cls_of, names, sources, parent = parse(blob)
    written, chars, index = 0, 0, []
    for r, src in sources.items():
        cname = cls_of.get(r)
        if cname not in SCRIPT_CLASSES:
            continue
        path = full_path(r, names, parent)
        rel = path.replace(".", os.sep) + SCRIPT_CLASSES[cname]
        dest = os.path.join(out_dir, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "w", encoding="utf-8", newline="") as f:
            f.write(src)
        written += 1; chars += len(src)
        index.append({"path": path, "className": cname, "chars": len(src)})
    index.sort(key=lambda e: e["path"])
    with open(os.path.join(out_dir, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"place": os.path.basename(place), "scripts": index}, f, indent=1)
    return {"scripts": written, "chars": chars}


def self_test():
    # LZ4: literal "abcd" then a match of length 8 at offset 4 -> "abcdabcdabcd"
    assert lz4_block(bytes([0x44]) + b"abcd" + bytes([4, 0]), 12) == b"abcdabcdabcd"
    # interleaved zigzag: values [1, -1, 2] -> zigzag [2, 1, 4]
    enc = bytes([0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 1, 4])
    assert interleaved_i32(enc, 0, 3)[0] == [1, -1, 2]
    assert refs(enc, 0, 3)[0] == [1, 0, 2]
    print(json.dumps({"self_test": "ok"}))


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
    else:
        print(json.dumps(extract(sys.argv[1], sys.argv[2])))
