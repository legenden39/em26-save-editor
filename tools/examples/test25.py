# The page notices when the game saved again: save time stamp, Reload button. Run: python test25.py <repo folder>
import os, re, shutil, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
repo = sys.argv[1]
sys.path.insert(0, repo)
import editor as e

save_root = os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow\NeuronaGames\EsportsManager\Save")
slot = next(d for d in sorted(os.listdir(save_root)) if os.path.isfile(os.path.join(save_root, d, "SlotData.mpack")))
tmp = tempfile.mkdtemp(prefix="em26-t25-")
try:
    shutil.copytree(os.path.join(save_root, slot), os.path.join(tmp, "Save", slot), ignore=shutil.ignore_patterns("Backups"))
    store = e.Store(os.path.join(tmp, "Save"))
    data = os.path.join(tmp, "Save", slot, "SlotData.mpack")

    first = store.save_stamp(slot)["stamp"]
    assert first == str(os.stat(data).st_mtime_ns)
    assert str(store.load(slot).stamp) == first

    # The game saves again: the stamp changes, and an old stamp can no longer save
    os.utime(data, ns=(os.stat(data).st_atime_ns, os.stat(data).st_mtime_ns + 5_000_000_000))
    second = store.save_stamp(slot)["stamp"]
    assert second != first
    try:
        store.write(store.load(slot), first, {})
        raise AssertionError("old stamp should be refused")
    except e.UserError as err:
        assert "Click Reload" in str(err), err

    for bad in ("", "..", "../" + slot, slot + "/..", "nope"):
        try:
            store.save_stamp(bad)
            raise AssertionError(f"accepted bad slot {bad!r}")
        except e.UserError:
            pass
finally:
    shutil.rmtree(tmp, ignore_errors=True)

html = open(os.path.join(repo, "editor.html"), encoding="utf-8").read()
assert 'id="reloadSaveBtn"' in html
for needle in ("async function reloadSave(", "async function checkSaveStamp(", "setInterval(checkSaveStamp",
               '"/api/saveStamp?', 'action: { label: "Reload"'):
    assert needle in html, needle
assert re.search(r"if \(!dirty\(\)\) \{\s*await reloadSave\(s\)", html)

print("ALL RELOAD TESTS PASSED")
