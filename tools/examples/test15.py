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
shutil.rmtree("t16", ignore_errors=True)
shutil.copytree(src, f"t16/Save/{SLOT}")
orig = open(f"t16/Save/{SLOT}/SlotData.mpack", "rb").read()
store = e.Store(os.path.abspath("t16/Save"))
save = store.load(SLOT)
stamp = lambda: str(save.stamp)

# 1. Sponsor sign (Tier 4 Louis Vuitton, Apparel - not taken) + drop + duplicate type rejected
inc = e.api_income(save)
lv = next(s for s in inc["availableSponsors"] if s["name"] == "Louis Vuitton")
assert lv["tier"] == 4 and not lv["typeTaken"]
e.api_sponsor_sign(store, save, {"stamp": stamp(), "sponsorId": lv["id"]})
inc2 = e.api_income(save)
assert any(s["name"] == "Louis Vuitton" for s in inc2["sponsors"])
# Try signing Nike (also Apparel) -> must fail
nike = next(s for s in inc2["availableSponsors"] if s["name"] == "Nike")
assert nike["typeTaken"]
try:
    e.api_sponsor_sign(store, save, {"stamp": stamp(), "sponsorId": nike["id"]})
    raise AssertionError("Duplicate type not rejected")
except e.UserError as ex:
    print("OK afvist dublet-type:", ex)
# Drop G FUEL and sign Mondelez (Tier 4 Consumables)
gfuel = next(s for s in inc2["sponsors"] if s["name"] == "G FUEL")
e.api_sponsor_drop(store, save, {"stamp": stamp(), "sponsorId": gfuel["id"]})
inc3 = e.api_income(save)
assert all(s["name"] != "G FUEL" for s in inc3["sponsors"])
mondelez = next(s for s in inc3["availableSponsors"] if s["name"] == "Mondelez")
assert not mondelez["typeTaken"]
e.api_sponsor_sign(store, save, {"stamp": stamp(), "sponsorId": mondelez["id"]})
# Reset a sponsor goal
first_goal = e.api_income(save)["sponsors"][0]["goals"][0]["key"]
e.api_sponsor_reset_goal(store, save, {"stamp": stamp(), "key": first_goal})

# 2. Gear bonuses + stock best
g = e.api_gear(save)
k50 = next(x for x in g["shop"] if x["id"] == "keyboard_50")
assert "Skill" in k50["bonuses"] and k50["bonuses"]["Skill"] > 0.2
r_stock = e.api_gear_stock_best(store, save, {"stamp": stamp()})
print("Stocked best gear:", r_stock["added"])
assert r_stock["added"] == 10
assert e.api_gear(save)["owned"] == g["owned"] + 10

# 3. Heal injured player CyberFocus (status 0 -> 4 clears injury history f[13][1])
cf = save.by_id["CyberFocus"]
assert len(save.doc.record(cf["s"], cf["i"]).value[13].value[1].value) == 1
e.api_save(store, save, {"stamp": stamp(), "ref": cf["ref"], "fields": {"status": 4}})
assert save.doc.record(cf["s"], cf["i"]).value[13].value[0].value == 4
assert len(save.doc.record(cf["s"], cf["i"]).value[13].value[1].value) == 0

# 4. Veto maps (FirstPick / FirstBan) on my club
e.api_save(store, save, {"stamp": stamp(), "club": {"firstPick": "mirage", "firstBan": "nuke"}})
club = e.api_club(save)
assert next(f["value"] for f in club["club"] if f["key"] == "firstPick") == "mirage"
assert next(f["value"] for f in club["club"] if f["key"] == "firstBan") == "nuke"
e.api_save(store, save, {"stamp": stamp(), "club": {"firstPick": ""}})
assert next(f["value"] for f in e.api_club(save)["club"] if f["key"] == "firstPick") == ""

data = open(f"t16/Save/{SLOT}/SlotData.mpack", "rb").read()
full = sf.parse(data)
a = sf.parse(orig)
secs = [i for i, (x, y) in enumerate(zip(a.value, full.value)) if sf.raw_of(orig, x) != sf.raw_of(data, y)]
print("fuld kontrol", full.end == len(data), "ændrede sektioner", secs)
assert full.end == len(data) and secs == [9, 10, 14, 16]
print("ALLE BØLGE-3 BACKEND-TESTS BESTÅET!")
