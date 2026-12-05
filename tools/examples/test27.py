# "What changed?" for backups: Store.backup_diff, diff_saves and the Backups page. Run: python test27.py <repo folder>
import os, shutil, sys, tempfile
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
repo = sys.argv[1]
sys.path.insert(0, repo)
import editor as e

save_root = os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow\NeuronaGames\EsportsManager\Save")
slot = next(d for d in sorted(os.listdir(save_root)) if os.path.isfile(os.path.join(save_root, d, "SlotData.mpack")))
tmp = tempfile.mkdtemp(prefix="em26-t27-")
try:
    shutil.copytree(os.path.join(save_root, slot), os.path.join(tmp, "Save", slot), ignore=shutil.ignore_patterns("Backups"))
    store = e.Store(os.path.join(tmp, "Save"))
    save = store.load(slot)
    p = next(x for x in save.people if x["team"] == save.tag and not x["staff"])
    store.write(save, save.stamp, e.potential_edits(save, p, 99))
    name = next(iter(store.backup_files(slot)))
    d = store.backup_diff(slot, name)
    assert d["club"] == [] and d["morePeople"] == 0 and d["gone"] == [] and d["other"] == [], d
    assert len(d["people"]) == 1 and d["people"][0]["nick"] == p["nick"] and d["people"][0]["mine"], d["people"]
    assert d["people"][0]["changes"] == [{"what": "Potential / Ceiling (%)", "old": d["people"][0]["changes"][0]["old"],
                                          "new": "99 %"}], d["people"][0]["changes"]
    # Unknown backups are refused
    for bad in ("", "nope", "../" + name):
        try:
            store.backup_diff(slot, bad)
            raise AssertionError(f"accepted {bad!r}")
        except e.UserError:
            pass
finally:
    shutil.rmtree(tmp, ignore_errors=True)

html = open(os.path.join(repo, "editor.html"), encoding="utf-8").read()
for needle in ("async function toggleBackupDiff(", 'api("backupDiff", { file: r.file })', '"What changed?"', "Hide changes",
               "Your own team is always listed first."):
    assert needle in html, needle
assert '"/api/backupDiff"' in open(os.path.join(repo, "editor.py"), encoding="utf-8").read()
print("ALL BACKUP DIFF TESTS PASSED")
