import sys, os, shutil
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, sys.argv[1])
import editor as e
import savefile as sf

src = os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow\NeuronaGames\EsportsManager\Save\17382")
shutil.rmtree("t17", ignore_errors=True)
shutil.copytree(src, "t17/Save/17382")
orig = open("t17/Save/17382/SlotData.mpack", "rb").read()
store = e.Store(os.path.abspath("t17/Save"))
save = store.load("17382")
stamp = lambda: str(save.stamp)

# 1. Active map pool (swap Cache(8) out for Overpass(4))
club = e.api_club(save)
assert club["mapPool"] == [0, 1, 2, 3, 5, 7, 8]
assert len(club["postings"]) > 0
e.api_map_pool(store, save, {"stamp": stamp(), "maps": [0, 1, 2, 3, 4, 5, 7]})
assert e.api_club(save)["mapPool"] == [0, 1, 2, 3, 4, 5, 7]
try:
    e.api_map_pool(store, save, {"stamp": stamp(), "maps": [0, 1, 2]})
    raise AssertionError("Not 7 maps not rejected")
except e.UserError as ex:
    print("OK afvist map pool:", ex)

# 2. Move ZywOo from Vitality to Spirit, then release ZywOo from Spirit
zywoo = save.by_id["ZywOo"]
e.api_move(store, save, {"stamp": stamp(), "ref": zywoo["ref"], "team": "Spirit", "end": "2029-01-01", "wage": 9000})
assert save.by_id["ZywOo"]["team"] == "Spirit"
e.api_release(store, save, {"stamp": stamp(), "ref": zywoo["ref"], "anyTeam": True})
assert save.by_id["ZywOo"]["free"] is True

# 3. Trophies & achPoints on own club and another team
e.api_save(store, save, {"stamp": stamp(), "club": {"trophies": 5, "achPoints": 42}})
c2 = {f["key"]: f["value"] for f in e.api_club(save)["club"]}
assert c2["trophies"] == 5 and c2["achPoints"] == 42

data = open("t17/Save/17382/SlotData.mpack", "rb").read()
full = sf.parse(data)
a = sf.parse(orig)
secs = [i for i, (x, y) in enumerate(zip(a.value, full.value)) if sf.raw_of(orig, x) != sf.raw_of(data, y)]
print("fuld kontrol", full.end == len(data), "ændrede sektioner", secs)
assert full.end == len(data) and secs == [9, 10, 22]
print("ALLE BØLGE-4 BACKEND-TESTS BESTÅET!")
