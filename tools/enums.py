"""Read enum members and their values from a .NET assembly without loading it."""
import struct, sys, re

d = open(r"C:\Program Files (x86)\Steam\steamapps\common\Esports Manager 2026\BepInEx\interop\EsportsManager.dll", "rb").read()
u16 = lambda o: struct.unpack_from("<H", d, o)[0]
u32 = lambda o: struct.unpack_from("<I", d, o)[0]

pe = u32(0x3c)
nsec, optsize = u16(pe + 6), u16(pe + 20)
opt = pe + 24
secs = [(u32(s + 12), u32(s + 8), u32(s + 20)) for s in (opt + optsize + 40 * i for i in range(nsec))]
off = lambda rva: next(raw + rva - va for va, size, raw in secs if va <= rva < va + size)
dirs = opt + (96 if u16(opt) == 0x10b else 112)
meta = off(u32(off(u32(dirs + 14 * 8)) + 8))
p = meta + 16 + u32(meta + 12) + 2
count = u16(p)
p += 2
streams = {}
for _ in range(count):
    o = u32(p)
    end = d.index(b"\0", p + 8)
    streams[d[p + 8:end].decode()] = meta + o
    p += 8 + ((end - p - 8) // 4 + 1) * 4

t = streams["#~"]
heaps, valid = d[t + 6], struct.unpack_from("<Q", d, t + 8)[0]
rows = {}
p = t + 24
for i in range(64):
    if valid >> i & 1:
        rows[i] = u32(p)
        p += 4
S, G, B = (4 if heaps & 1 else 2), (4 if heaps & 2 else 2), (4 if heaps & 4 else 2)
idx = lambda tab: 4 if rows.get(tab, 0) > 0xffff else 2
coded = lambda bits, tabs: 4 if max(rows.get(x, 0) for x in tabs) >= 1 << (16 - bits) else 2
tdr = coded(2, (2, 1, 0x1b))
layout = {
    0: [2, S, G, G, G],
    1: [coded(2, (0, 0x1a, 0x23, 1)), S, S],
    2: [4, S, S, tdr, idx(4), idx(6)],
    3: [idx(4)],
    4: [2, S, B],
    5: [idx(6)],
    6: [4, 2, 2, S, B, idx(8)],
    7: [idx(8)],
    8: [2, 2, S],
    9: [idx(2), tdr],
    10: [coded(3, (2, 1, 0x1a, 6, 0x1b)), S, B],
    11: [1, 1, coded(2, (4, 8, 0x17)), B],
}
tables = {}
for i in range(12):
    out = []
    for _ in range(rows.get(i, 0)):
        row = []
        for w in layout[i]:
            row.append(int.from_bytes(d[p:p + w], "little"))
            p += w
        out.append(row)
    tables[i] = out


def string(i):
    s = streams["#Strings"] + i
    return d[s:d.index(b"\0", s)].decode("utf-8", "replace")


def blob(i):
    s = streams["#Blob"] + i
    return d[s + 1:s + 1 + d[s]]


consts = {r[2] >> 2: int.from_bytes(blob(r[3]), "little", signed=True) for r in tables[11] if r[2] & 3 == 0}
types, fields = tables[2], tables[4]
for n, row in enumerate(types):
    first = row[4]
    last = types[n + 1][4] if n + 1 < len(types) else len(fields) + 1
    members = [(consts[f], string(fields[f - 1][1])) for f in range(first, last) if f in consts]
    if not members:
        continue
    name = string(row[1])
    if re.search(sys.argv[1], name + " " + " ".join(m for _, m in members), re.I):
        print(f"{string(row[2])}.{name}: " + ", ".join(f"{v}={m}" for v, m in members))
