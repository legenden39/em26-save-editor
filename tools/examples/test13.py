import sys, os, shutil, time
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, sys.argv[1])
import editor as e
import savefile as sf

src = os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow\NeuronaGames\EsportsManager\Save\17382")
shutil.rmtree("t14", ignore_errors=True)
shutil.copytree(src, "t14/Save/17382")
orig = open("t14/Save/17382/SlotData.mpack", "rb").read()
store = e.Store(os.path.abspath("t14/Save"))
save = store.load("17382")
stamp = lambda: str(save.stamp)

# 1. Transferpriser
tr = e.api_transfers(save)
assert tr["count"] == 60 and tr["loans"] == 6
sale = next(r["nick"] for r in tr["rows"] if not r["loan"])
loan = next(r["nick"] for r in tr["rows"] if r["loan"])
e.api_save(store, save, {"stamp": stamp(), "transferPrices": {sale: 1000, loan: 500}})
by_n = {r["nick"]: r for r in e.api_transfers(save)["rows"]}
assert by_n[sale]["price"] == 1000 and by_n[sale]["originalPrice"] == 1000 and by_n[loan]["price"] == 500

# 2. Potentiale
adk = save.by_id["ADK"]
e.api_save(store, save, {"stamp": stamp(), "ref": adk["ref"], "fields": {"potential": 95}})
f_adk = save.doc.record(adk["s"], adk["i"]).value
assert round(f_adk[62].value, 2) == 0.95 and round(f_adk[65].value, 2) == 0.95 and round(f_adk[58].value, 2) == 0.95

# 3. Flags (transferønske, lås, lønkrav, pension)
bura = save.by_id["bura"]
e.api_clear_flags(store, save, {"stamp": stamp(), "ref": bura["ref"], "what": "all"})
fb = e.describe(save, bura)["flags"]
assert not fb["wantsTransfer"] and fb["transferLock"] is None
izr = save.by_id["IZR"]
e.api_clear_flags(store, save, {"stamp": stamp(), "ref": izr["ref"], "what": "wage"})
assert not e.describe(save, izr)["flags"]["wageDemand"]

# 4. Bulk løn + potentiale
r = e.api_team(store, save, {"stamp": stamp(), "scope": "all", "wage": 1200, "potential": 100})
assert r["count"] > 5

# 5. PR + ERS
e.api_save(store, save, {"stamp": stamp(), "club": {"pr": 85, "ers": 1500}})
club = e.api_club(save)
assert [f["value"] for f in club["club"] if f["key"] == "pr"] == [85] and club["ers"] == 1500.0

# 7. Overblik
t0 = time.perf_counter()
ov = e.api_overview(save)
print(f"overview: {len(ov['players'])} players, {len(ov['teams'])} teams, {len(ov['staff'])} staff ({time.perf_counter()-t0:.2f}s)")
assert len(ov["players"]) == 6182 and len(ov["teams"]) == 534 and len(ov["staff"]) == 4909

# 8. Ugyldige input afvises
for fn in (
    lambda: e.api_save(store, save, {"stamp": stamp(), "transferPrices": {sale: -1}}),
    lambda: e.api_save(store, save, {"stamp": stamp(), "ref": adk["ref"], "fields": {"potential": 105}}),
    lambda: e.api_save(store, save, {"stamp": stamp(), "club": {"pr": 101}}),
    lambda: e.api_save(store, save, {"stamp": stamp(), "club": {"ers": 5000}}),
):
    try:
        fn()
        raise AssertionError("FEJL: ugyldigt input ikke afvist")
    except e.UserError as x:
        print("afvist:", x)

data = open("t14/Save/17382/SlotData.mpack", "rb").read()
full = sf.parse(data)
print("fuld kontrol", full.end == len(data))
a = sf.parse(orig)
secs = [i for i, (x, y) in enumerate(zip(a.value, full.value)) if sf.raw_of(orig, x) != sf.raw_of(data, y)]
print("ændrede sektioner", secs)
assert full.end == len(data) and secs == [9, 10, 21, 38, 45, 69]

# Achievements are gone (Steam does not unlock them)
assert not hasattr(e, "api_achievements") and not hasattr(e, "achievement_edits")
assert "/api/achievements" not in open(os.path.join(sys.argv[1], "editor.py"), encoding="utf-8").read()
html = open(os.path.join(sys.argv[1], "editor.html"), encoding="utf-8").read().lower()
assert "achievementsview" not in html and "goachievements" not in html
