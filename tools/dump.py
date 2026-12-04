"""Kort oversigt over alle sektioner i et gemt spil.
Brug: python tools/dump.py <sti til SlotData.mpack> [sektion ...]"""
import os, sys
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import savefile as sf


def show(n, depth=3):
    if n.kind == "ext":
        return "D:" + str(sf.read_date(n))
    if n.kind == "map":
        kv = n.value
        if not depth:
            return f"<map {len(kv) // 2}>"
        return {str(show(kv[j], 0)): show(kv[j + 1], depth - 1) for j in range(0, min(len(kv), 16), 2)}
    if n.kind == "array":
        return [show(x, depth - 1) for x in n.value[:10]] if depth else f"<{len(n.value)}>"
    return round(n.value, 3) if n.kind == "float" else n.value


data = open(sys.argv[1], "rb").read()
top = sf.parse(data)
wanted = {int(x) for x in sys.argv[2:]}
for i, n in enumerate(top.value):
    if wanted and i not in wanted:
        continue
    size = len(n.value) // (2 if n.kind == "map" else 1) if n.kind in ("array", "map") else ""
    if i in sf.LAZY_SECTIONS and not wanted:
        print(f"== {i} {n.kind} {size} (stor sektion)")
        continue
    print(f"== {i} {n.kind} {size} :: {str(show(n, 3))[:600]}")
