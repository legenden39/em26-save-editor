"""Bølge 5: karriere-sikkerhed (konkurs, inaktivitet, retssager) og forstærkning af udstyr.
Brug: python test17.py <mappe med editor.py>  (kører på en kopi i den aktuelle mappe)."""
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
shutil.rmtree("t18", ignore_errors=True)
shutil.copytree(src, f"t18/Save/{SLOT}")
orig = open(f"t18/Save/{SLOT}/SlotData.mpack", "rb").read()
store = e.Store(os.path.abspath("t18/Save"))
save = store.load(SLOT)
stamp = lambda: str(save.stamp)


def rejected(body, what):
    try:
        e.api_save(store, save, dict(body, stamp=stamp()))
    except e.UserError as ex:
        print("OK afvist", what + ":", ex)
        return
    raise AssertionError(what + " blev ikke afvist")


# 1. Karriere-sikkerhed
c = e.career_settings(save)
print("før:", c["bankruptcy"], c["inactivity"], c["lawsuit"])
rejected({"career": {"lawsuitInterval": 0}}, "interval 0")
rejected({"career": {"lawsuitInterval": 99999}}, "interval for stort")
e.api_save(store, save, {"stamp": stamp(), "career": {"resetBankruptcy": True, "resetInactivity": True,
                                                       "resetLawsuits": True, "lawsuitInterval": 365}})
c = e.career_settings(save)
today = sf.read_date(save.doc.section(e.GLOBALS).value[0])
print("efter:", c["bankruptcy"], c["inactivity"], c["lawsuit"])
assert c["bankruptcy"] == {"stage": 0, "date": "", "ended": False}
assert c["inactivity"] == {"stage": 0, "date": today, "ended": False}
assert c["lawsuit"]["daysSince"] == 0 and c["lawsuit"]["interval"] == 365 and c["lawsuit"]["thisYear"] == 0

# 2. Forstærk udstyr: basis-udstyr har ingen bonus -> afvist; vælg det bedste, gem, forstærk ×2
rejected({"gearBoost": {"factor": 2}}, "ingen bonusser")
rejected({"gearBoost": {"factor": 9}}, "faktor 9")
best = {}
for g in e.api_gear(save)["shop"]:
    if g["slot"] not in best or (g["stars"], g["price"]) > (best[g["slot"]]["stars"], best[g["slot"]]["price"]):
        best[g["slot"]] = g
rejected({"gear": {str(s): g["id"] for s, g in best.items()}, "gearBoost": {"factor": 2}}, "valg + forstærk samtidig")
e.api_save(store, save, {"stamp": stamp(), "gear": {str(s): g["id"] for s, g in best.items()}})
before = {s["slot"]: s["bonuses"] for s in e.api_gear(save)["slots"]}
e.api_save(store, save, {"stamp": stamp(), "gearBoost": {"factor": 2}})
after = {s["slot"]: s["bonuses"] for s in e.api_gear(save)["slots"]}
n = 0
for slot, b in before.items():
    for k, v in b.items():
        assert abs(after[slot][k] - min(v * 2, 100)) < 0.01, (slot, k, v, after[slot][k])
        n += 1
assert n > 0
shop = {g["id"]: g["bonuses"] for g in e.api_gear(save)["shop"]}
assert all(shop[best[s]["id"]] == before[s] for s in before), "butikken må ikke ændres"
print("forstærket", n, "bonusser, butikken uændret")

data = open(f"t18/Save/{SLOT}/SlotData.mpack", "rb").read()
full = sf.parse(data)
a = sf.parse(orig)
secs = [i for i, (x, y) in enumerate(zip(a.value, full.value)) if sf.raw_of(orig, x) != sf.raw_of(data, y)]
print("fuld kontrol", full.end == len(data), "ændrede sektioner", secs)
# 40 (konkurs) står allerede på nul i dette gemte spil, så nulstillingen giver samme bytes.
assert full.end == len(data) and set(secs) <= {14, 15, 33, 40, 43} and {14, 15, 33, 43} <= set(secs)
print("ALLE BØLGE-5 TESTS BESTÅET!")
