"""Self-update with a fake GitHub release, installed into a COPY of the program (never the real folder).
Use: python test20.py <folder with editor.py>  (makes its files in the current folder)."""
import hashlib, io, json, os, shutil, sys, zipfile
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
src = os.path.abspath(sys.argv[1])
sys.path.insert(0, src)
import updater as u

here = os.path.abspath("t20/app")
shutil.rmtree("t20", ignore_errors=True)
os.makedirs(os.path.join(here, "backup", "17382"))
for f in ("editor.py", "editor.html", "savefile.py", "updater.py", "CHANGELOG.md"):
    shutil.copy2(os.path.join(src, f), here)
open(os.path.join(here, "backup", "17382", "SlotData.mpack"), "wb").write(b"my backup")
open(os.path.join(here, "settings.json"), "w").write('{"saveDir": "X"}')


def make_zip(version, extra=None, drop=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for f in ("editor.py", "editor.html", "savefile.py", "updater.py", "CHANGELOG.md"):
            if f == drop:
                continue
            data = open(os.path.join(src, f), "rb").read()
            if f == "updater.py":
                data = data.replace(f'VERSION = "{u.VERSION}"'.encode(), f'VERSION = "{version}"'.encode())
            z.writestr(f"EM26-Save-Editor/{f}", data)
        z.writestr("EM26-Save-Editor/backup/17382/SlotData.mpack", b"EVIL: must never overwrite backups")
        z.writestr("EM26-Save-Editor/settings.json", b"{}")
        z.writestr("EM26-Save-Editor/../escape.txt", b"must not leave the folder")
        for name, data in (extra or {}).items():
            z.writestr(name, data)
    return buf.getvalue()


def fake_release(version, blob, digest=True, url=None):
    asset = {"name": f"EM26-Save-Editor-{version}.zip", "size": len(blob),
             "browser_download_url": url or f"{u.DOWNLOAD_PREFIX}v{version}/EM26-Save-Editor-{version}.zip"}
    if digest:
        asset["digest"] = "sha256:" + hashlib.sha256(blob).hexdigest()
    release = {"tag_name": f"v{version}", "body": "- Better things", "html_url": "https://example/rel", "assets": [asset]}
    news = [{"id": "n1", "title": "Hi", "text": "Update please"}, {"no": "id"}]

    def fetch(url, limit=0, timeout=0):
        if url == u.API_LATEST:
            return json.dumps(release).encode()
        if url == u.NEWS_URL:
            return json.dumps(news).encode()
        if url == asset["browser_download_url"]:
            return blob
        raise OSError("offline")
    u.fetch = fetch


def expect_error(info, what):
    try:
        u.install(here, info)
    except u.UpdateError as e:
        print("OK refused", what + ":", e)
        return
    raise AssertionError(what + " was installed")


assert u.version_tuple("v1.10.0") > u.version_tuple("1.9.3") > u.version_tuple("0.9")
# Offline: no crash, nothing new
u.fetch = lambda *a, **k: (_ for _ in ()).throw(OSError("offline"))
info = u.check(force=True)
assert not info["newer"] and info["error"] and info["news"] == []
# Same version: nothing to install
fake_release(u.VERSION, make_zip(u.VERSION))
assert not u.check(force=True)["newer"]
# Tampered download (checksum mismatch)
good = make_zip("9.9.9")
fake_release("9.9.9", good)
info = u.check(force=True)
assert info["newer"] and info["latest"] == "9.9.9" and [n["id"] for n in info["news"]] == ["n1"]
info["asset"]["sha256"] = "0" * 64
expect_error(info, "bad checksum")
# Download from somewhere else than the project's releases is never offered
fake_release("9.9.9", good, url="https://evil.example/EM26-Save-Editor-9.9.9.zip")
assert u.check(force=True)["asset"] is None
expect_error(u.check(force=True), "foreign download")
# Broken update (missing savefile.py)
bad = make_zip("9.9.9", drop="savefile.py")
fake_release("9.9.9", bad)
expect_error(u.check(force=True), "missing file")
assert 'VERSION = "9.9.9"' not in open(os.path.join(here, "updater.py")).read(), "nothing may change on refusal"
# Developer copy is never overwritten
os.makedirs(os.path.join(here, ".git"))
assert not u.can_install(here)
os.rmdir(os.path.join(here, ".git"))
assert u.can_install(here)
# Good update
fake_release("9.9.9", good)
previous = u.install(here, u.check(force=True))
assert 'VERSION = "9.9.9"' in open(os.path.join(here, "updater.py")).read()
assert open(os.path.join(here, "backup", "17382", "SlotData.mpack"), "rb").read() == b"my backup"
assert open(os.path.join(here, "settings.json")).read() == '{"saveDir": "X"}'
assert not os.path.exists(os.path.abspath("t20/escape.txt"))
assert os.path.isfile(os.path.join(previous, "editor.py")) and f'VERSION = "{u.VERSION}"' in open(os.path.join(previous, "updater.py")).read()
print("OK installed 9.9.9; backups, settings kept; old version kept in", os.path.relpath(previous, here))
print("ALL UPDATE TESTS PASSED")
