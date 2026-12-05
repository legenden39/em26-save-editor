# Wonderkid on the New Player page: potential when creating a player, the button, and the Nexus link in the update banner.
# Run from a temp folder: python test26.py <repo folder>
import os, shutil, sys, tempfile
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
repo = sys.argv[1]
sys.path.insert(0, repo)
import editor as e

save_root = os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow\NeuronaGames\EsportsManager\Save")
slot = next(d for d in sorted(os.listdir(save_root)) if os.path.isfile(os.path.join(save_root, d, "SlotData.mpack")))
tmp = tempfile.mkdtemp(prefix="em26-t26-")
try:
    shutil.copytree(os.path.join(save_root, slot), os.path.join(tmp, "Save", slot), ignore=shutil.ignore_patterns("Backups"))
    store = e.Store(os.path.join(tmp, "Save"))
    save = store.load(slot)
    y, m, d = save.game_date.split("-")
    birth = f"{int(y) - 16}-{m}-{min(int(d), 28):02d}"

    # Out of range potential is refused and nothing is written
    try:
        e.api_create(store, save, {"stamp": str(save.stamp), "nick": "WonderBad", "potential": 150})
        raise AssertionError("potential 150 should be refused")
    except e.UserError:
        pass

    save = store.load(slot)
    res = e.api_create(store, save, {"stamp": str(save.stamp), "nick": "WonderTest", "birth": birth,
                                     "role": 2, "role2": 0, "stats": 12, "potential": 97})
    save = store.load(slot)
    p = save.person(res["ref"])
    assert p["nick"] == "WonderTest" and p["team"] == save.tag, p
    f = save.doc.record(p["s"], p["i"]).value
    assert abs(f[e.P_FIXED_POTENTIAL].value - 0.97) < 1e-6, f[e.P_FIXED_POTENTIAL].value
    shown = e.describe(save, p)
    assert shown.get("birth", "").startswith(birth[:4]) or birth in str(shown), shown.get("birth")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

html = open(os.path.join(repo, "editor.html"), encoding="utf-8").read()
for needle in ('id="wonderkidButton"', 'id="cPot"', "function fillWonderkid(", "potential: $(\"cPot\").value",
               '$("wonderkidButton").onclick = fillWonderkid', 'gameDate = data.gameDate || gameDate',
               'const NEXUS_URL = "https://www.nexusmods.com/esportsmanager2026/mods/130"', '"Nexus page")'):
    assert needle in html, needle

print("ALL WONDERKID TESTS PASSED")
