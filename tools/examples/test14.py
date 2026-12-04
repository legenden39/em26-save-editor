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
shutil.rmtree("t15", ignore_errors=True)
shutil.copytree(src, f"t15/Save/{SLOT}")
orig = open(f"t15/Save/{SLOT}/SlotData.mpack", "rb").read()
store = e.Store(os.path.abspath("t15/Save"))
save = store.load(SLOT)
stamp = lambda: str(save.stamp)

# 1. Startopstilling
e.api_lineup(store, save, {"stamp": stamp(), "starters": ["MagnumZ", "IZR", "phenom5", "ADK", "Hack1ng"]})
assert {x["nick"] for x in e.team_lineup(save) if x["starter"]} == {"MagnumZ", "IZR", "phenom5", "ADK", "Hack1ng"}

# 2. Transferliste tilføj + fjern
zywoo = save.by_id["ZywOo"]
e.api_transfer_add(store, save, {"stamp": stamp(), "ref": zywoo["ref"], "price": 5000, "loan": False})
assert any(r["nick"] == "ZywOo" and r["price"] == 5000 for r in e.api_transfers(save)["rows"])
e.api_transfer_remove(store, save, {"stamp": stamp(), "nick": "ZywOo"})
assert all(r["nick"] != "ZywOo" for r in e.api_transfers(save)["rows"])

# 3. Udvidet sponsorstyring
inc = e.api_income(save)
g_item = next(g for s in inc["sponsors"] for g in s["goals"] if g["reward"] == "item")
g_money = next(g for s in inc["sponsors"] for g in s["goals"] if g["reward"] == "money")
best = inc["gearBySlot"][str(g_item["slot"])][0]["id"]
e.api_save(store, save, {"stamp": stamp(), "goalProgress": {g_money["key"]: g_money["target"] - 1}, "rewardItems": {g_item["key"]: best}})

# 4. Karriereindstillinger
e.api_save(store, save, {"stamp": stamp(), "career": {"undismissable": True, "compatriotsOnly": True, "freezeAiMonths": 0, "nextLoanDate": ""}})
assert e.career_settings(save)["undismissable"] is True and e.career_settings(save)["nextLoanDate"] == ""

# 5. Holdets træningsplan
to = e.api_training_overview(save)
coach_id = to["trainers"][0]["trainer"]
e.api_save(store, save, {"stamp": stamp(), "teamTraining": {f"MagnumZ::{coach_id}": [1, 2, 3]}})

# 6. Redigér andet hold
e.api_save(store, save, {"stamp": stamp(), "teamTag": "Vitality", "teamFields": {"pr": 50, "ers": 1000}, "teamBudgets": {"transfer": 123456}})

data = open(f"t15/Save/{SLOT}/SlotData.mpack", "rb").read()
full = sf.parse(data)
a = sf.parse(orig)
secs = [i for i, (x, y) in enumerate(zip(a.value, full.value)) if sf.raw_of(orig, x) != sf.raw_of(data, y)]
print("fuld kontrol", full.end == len(data), "ændrede sektioner", secs)
assert full.end == len(data) and secs == [9, 10, 16, 23, 47, 50, 54, 69, 74]
