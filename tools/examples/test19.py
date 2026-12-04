"""Choosing the save folder: pasted paths are understood, wrong folders are refused, test copies never touch settings.
Use: python test19.py <folder with editor.py>  (makes its files in the current folder)."""
import os, sys, shutil
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, sys.argv[1])
import editor as e

src = os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow\NeuronaGames\EsportsManager\Save\17382")
root = os.path.abspath(os.path.join("t19", "LocalLow", "NeuronaGames", "EsportsManager", "Save"))
shutil.rmtree("t19", ignore_errors=True)
shutil.copytree(src, os.path.join(root, "17382"))
os.makedirs("t19/empty")
settings_before = open(e.SETTINGS_FILE, "rb").read() if os.path.isfile(e.SETTINGS_FILE) else None

# Every reasonable way of pointing at the saves lands on the Save folder
for pasted in (root, f'"{root}"', root + os.sep, os.path.join(root, "17382"),
               os.path.join(root, "17382", "SlotData.mpack"), os.path.dirname(root),
               os.path.abspath("t19/LocalLow/NeuronaGames"), os.path.abspath("t19/LocalLow")):
    assert e.normalize_save_dir(pasted) == root, pasted
assert e.normalize_save_dir(os.path.abspath("t19/empty")) is None
assert e.normalize_save_dir("") is None
assert e.normalize_save_dir(os.path.abspath("t19/does-not-exist")) is None
print("OK pasted paths understood, empty/missing folders refused")

store = e.Store(os.path.abspath("t19/empty"))
assert store.slots() == [] and store.save_dir_info()["slots"] == 0
try:
    store.set_save_dir(os.path.abspath("t19/empty"))
    raise AssertionError("empty folder accepted")
except e.UserError as ex:
    print("OK refused:", ex)
info = store.set_save_dir(os.path.join(root, "17382"))
assert info["path"] == root and info["slots"] == 1 and info["custom"]
assert [s["id"] for s in store.slots()] == ["17382"]
save = store.load("17382")
assert save.team_name
back = store.set_save_dir("")  # "Find automatically" on a test copy goes back to the copy, never the real saves
assert back["path"] == os.path.abspath("t19/empty") and not back["custom"]
after = open(e.SETTINGS_FILE, "rb").read() if os.path.isfile(e.SETTINGS_FILE) else None
assert after == settings_before, "a test copy must not change the real settings"
print("OK switched folder and loaded the save; settings untouched")
print("ALL SAVE-FOLDER TESTS PASSED")
