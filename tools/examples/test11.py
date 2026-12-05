import sys, os, shutil
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, sys.argv[1])
import editor as e
import savefile as sf

SAVES = os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow\NeuronaGames\EsportsManager\Save")
# The save slot to copy: EM26_TEST_SAVE, or the first slot found. Tests only ever change the copy.
src = os.environ.get("EM26_TEST_SAVE") or sorted(d.path for d in os.scandir(SAVES) if os.path.isfile(os.path.join(d.path, "SlotData.mpack")))[0]
SLOT = os.path.basename(src)
shutil.rmtree("t12", ignore_errors=True)
shutil.copytree(src, f"t12/Save/{SLOT}")
orig = open(f"t12/Save/{SLOT}/SlotData.mpack", "rb").read()
store = e.Store(os.path.abspath("t12/Save"))
save = store.load(SLOT)
stamp = lambda: str(save.stamp)


def expect_error(body):
    try:
        e.api_save(store, save, {"stamp": stamp(), **body}); print("  FEJL: ikke afvist")
    except e.UserError as x:
        print("  afvist:", x)


g = e.api_gear(save)
print("pladser", [(s["label"], s["equipped"]) for s in g["slots"]], "ejer", g["owned"], "butik", len(g["shop"]))
best = {}
for it in g["shop"]:
    if it["slot"] not in best or (it["stars"], it["price"]) > (best[it["slot"]]["stars"], best[it["slot"]]["price"]):
        best[it["slot"]] = it
mouse = next(it for it in g["shop"] if it["id"] == "mouse_10")
e.api_save(store, save, {"stamp": stamp(), "gear": {str(s): it["id"] for s, it in best.items()},
                         "shopPrices": {str(mouse["key"]): 1}})
g2 = e.api_gear(save)
print("efter", [(s["label"], s["equipped"]) for s in g2["slots"]], "ejer", g2["owned"])
print("mus pris", next(it["price"] for it in g2["shop"] if it["id"] == "mouse_10"))
# skift igen: ejet antal må ikke vokse for det samme
e.api_save(store, save, {"stamp": stamp(), "gear": {"1": "mouse_0"}})
g3 = e.api_gear(save)
print("tilbage til basis-mus", next(s["equipped"] for s in g3["slots"] if s["slot"] == 1), "ejer", g3["owned"])
expect_error({"gear": {"1": "keyboard_5"}})
expect_error({"gear": {"1": "nope"}})
expect_error({"shopPrices": {"9999": 5}})
expect_error({"shopPrices": {"0": -5}})
data = open(f"t12/Save/{SLOT}/SlotData.mpack", "rb").read()
full = sf.parse(data)
print("fuld kontrol", full.end == len(data))
a = sf.parse(orig)
print("ændrede sektioner", [i for i, (x, y) in enumerate(zip(a.value, full.value)) if sf.raw_of(orig, x) != sf.raw_of(data, y)])
print("15:", [x.value[2].value for x in full.value[15].value])
