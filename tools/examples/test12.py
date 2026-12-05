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
shutil.rmtree("t13", ignore_errors=True)
shutil.copytree(src, f"t13/Save/{SLOT}")
orig = open(f"t13/Save/{SLOT}/SlotData.mpack", "rb").read()
store = e.Store(os.path.abspath("t13/Save"))
save = store.load(SLOT)
stamp = lambda: str(save.stamp)

# skala: højeste kortkendskab hos alle hold
hi = 0
for tn in save.doc.section(e.TEAMS).value:
    t = tn.value
    if len(t) > 31 and t[31].kind == "map":
        kv = t[31].value
        hi = max([hi] + [kv[j + 1].value for j in range(0, len(kv), 2) if kv[j + 1].kind == "float"])
print("højeste kortkendskab i spillet", round(hi, 1))

print("kort", e.map_training(save)[1])
e.api_save(store, save, {"stamp": stamp(), "maps": {"0": 100, "2": 87.5}})
print("efter", e.map_training(save)[1][:3])
t = save.team()
print("alle tre kort", [round(t[f].value[1].value, 1) for f in e.T_MAP_TRAINING])

me = [p for p in save.people if p["team"] == save.tag]
player = next(p for p in me if not p["staff"])
staff = next(p for p in me if p["staff"])
print("ry-felt spiller:", "title" in e.person_paths(save, player), " staff:", "title" in e.person_paths(save, staff))
info = next(f for f in e.describe(save, player)["fields"] if f["key"] == "title")
print("vist:", info["label"], info["value"], len(info["options"]))
e.api_save(store, save, {"stamp": stamp(), "ref": player["ref"], "fields": {"title": "9"}})
print("efter ret", player["nick"], save.doc.node((player["s"], player["i"], 55)).value)
staff_before = {p["ref"]: save.doc.node((p["s"], p["i"], 55)).value if len(save.doc.record(p["s"], p["i"]).value) > 55 else None
                for p in me if p["staff"]}
r = e.api_team(store, save, {"stamp": stamp(), "scope": "all", "title": "7"})
print("hele holdet:", r["count"], [save.doc.node((p["s"], p["i"], 55)).value for p in me if not p["staff"]])
staff_after = {p["ref"]: save.doc.node((p["s"], p["i"], 55)).value if len(save.doc.record(p["s"], p["i"]).value) > 55 else None
               for p in me if p["staff"]}
print("staff urørt", staff_before == staff_after)
for bad in ({"maps": {"0": 101}}, {"maps": {"42": 50}}):
    try:
        e.api_save(store, save, {"stamp": stamp(), **bad}); print("FEJL ikke afvist")
    except e.UserError as x:
        print("afvist:", x)
data = open(f"t13/Save/{SLOT}/SlotData.mpack", "rb").read()
full = sf.parse(data)
print("fuld kontrol", full.end == len(data))
a = sf.parse(orig)
print("ændrede sektioner", [i for i, (x, y) in enumerate(zip(a.value, full.value)) if sf.raw_of(orig, x) != sf.raw_of(data, y)])
