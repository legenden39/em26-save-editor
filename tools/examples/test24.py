# GodPanel-inspired feature tests: player quick actions (and later sponsor quests, academy, tournaments).
# Run from a temp folder: python test24.py <repo folder>
import sys, os, shutil
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, sys.argv[1])
import editor as e

src = os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow\NeuronaGames\EsportsManager\Save\17382")
shutil.rmtree("t24", ignore_errors=True)
shutil.copytree(src, "t24/Save/17382")
store = e.Store(os.path.abspath("t24/Save"))
save = store.load("17382")
stamp = lambda: str(save.stamp)

# 1. Player quick actions: initial stat values exposed and resetting back to initial round-trips cleanly
p = next(x for x in save.people if not x["staff"] and x["team"] == save.tag)
d = e.describe(save, p)
assert d["stats"] and all("initial" in s and 0 <= s["initial"] <= 20 for s in d["stats"]), d["stats"][:3]
# Max stats then reset to initial game values
e.api_save(store, save, {"stamp": stamp(), "ref": p["ref"], "stats": {str(s["key"]): 20 for s in d["stats"]}})
d_max = e.describe(save, save.person(p["ref"]))
assert all(s["value"] == 20.0 for s in d_max["stats"])
e.api_save(store, save, {"stamp": stamp(), "ref": p["ref"], "stats": {str(s["key"]): s["initial"] for s in d_max["stats"]}})
d_rst = e.describe(save, save.person(p["ref"]))
assert all(s["value"] == s["initial"] for s in d_rst["stats"])
print("player quick reset verified for", p["nick"])

html = open(os.path.join(sys.argv[1], "editor.html"), encoding="utf-8").read()
assert "Reset to game values" in html and "function shiftIsoDate(" in html

print("ALL GODPANEL FEATURE TESTS PASSED")
