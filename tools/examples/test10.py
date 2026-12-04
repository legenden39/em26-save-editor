import sys, os, shutil
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, sys.argv[1])
import editor as e
import savefile as sf

src = os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow\NeuronaGames\EsportsManager\Save\17382")
shutil.rmtree("t11", ignore_errors=True)
shutil.copytree(src, "t11/Save/17382")
orig = open("t11/Save/17382/SlotData.mpack", "rb").read()
store = e.Store(os.path.abspath("t11/Save"))
save = store.load("17382")
stamp = lambda: str(save.stamp)


def expect_error(fn, *a):
    try:
        fn(*a); print("  FEJL: ikke afvist")
    except e.UserError as x:
        print("  afvist:", x)


inc = e.api_income(save)
for s in inc["sponsors"]:
    print(s["name"], s["type"], [(g["key"], g["reward"], g["value"], g["done"], g["paid"]) for g in s["goals"]])
print("turneringer", len(inc["tournaments"]), inc["tournaments"][:3])
money = [g for s in inc["sponsors"] for g in s["goals"] if g["reward"] == "money"]
t0 = inc["tournaments"][0]
e.api_save(store, save, {"stamp": stamp(), "rewards": {money[0]["key"]: 1_000_000}, "prizes": {str(t0["key"]): 5_000_000}})
inc = e.api_income(save)
print("efter:", next(g["value"] for s in inc["sponsors"] for g in s["goals"] if g["key"] == money[0]["key"]),
      next(t["value"] for t in inc["tournaments"] if t["key"] == t0["key"]))
item = next(g for s in inc["sponsors"] for g in s["goals"] if g["reward"] == "item")
expect_error(e.api_save, store, save, {"stamp": stamp(), "rewards": {item["key"]: 5}})
expect_error(e.api_save, store, save, {"stamp": stamp(), "rewards": {"0:0": 5}})
expect_error(e.api_save, store, save, {"stamp": stamp(), "prizes": {"99999": 5}})
data = open("t11/Save/17382/SlotData.mpack", "rb").read()
full = sf.parse(data)
print("fuld kontrol", full.end == len(data))
a = sf.parse(orig)
print("ændrede sektioner", [i for i, (x, y) in enumerate(zip(a.value, full.value)) if sf.raw_of(orig, x) != sf.raw_of(data, y)])
