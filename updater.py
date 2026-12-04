"""Update check, self-update and news for the EM26 Save Editor.

Only talks to GitHub (the project's own repository) and sends no personal data: a plain GET with a generic
User-Agent. Players can switch it off ("checkUpdates": false in settings.json, or the toggle in Settings).

Release contract (see tools/build_release.py): a GitHub release tagged vX.Y.Z with one .zip asset whose name
starts with "EM26-Save-Editor". The zip holds the program files at its root or in one top folder.
"""
import hashlib, io, json, os, py_compile, re, shutil, tempfile, threading, time, urllib.request, zipfile

VERSION = "0.9.0"
REPO = "legenden39/em26-save-editor"
API_LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
NEWS_URL = f"https://raw.githubusercontent.com/{REPO}/main/news.json"
DOWNLOAD_PREFIX = f"https://github.com/{REPO}/releases/download/"
USER_AGENT = f"EM26-Save-Editor/{VERSION}"
CHECK_EVERY = 6 * 3600
MAX_DOWNLOAD = 150 * 1024 * 1024
# Never replaced by an update: the player's data, their settings, and the running Python.
KEEP = {"backup", "settings.json", "editor.token", ".git", "python", "__pycache__"}


class UpdateError(Exception):
    pass


def version_tuple(text):
    nums = re.findall(r"\d+", str(text or ""))[:3]
    return tuple(int(n) for n in nums + ["0"] * (3 - len(nums))) if nums else (0, 0, 0)


def fetch(url, limit=2 * 1024 * 1024, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json, */*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise UpdateError("The download is larger than expected.")
    return data


_cache = {"time": 0.0, "result": None}
_lock = threading.Lock()


def check(force=False):
    """Latest release + news. Never raises: offline or private repo just means "nothing new"."""
    with _lock:
        if not force and _cache["result"] and time.time() - _cache["time"] < CHECK_EVERY:
            return _cache["result"]
        result = {"current": VERSION, "latest": None, "newer": False, "notes": "", "url": "", "asset": None,
                  "news": [], "error": ""}
        try:
            rel = json.loads(fetch(API_LATEST))
            tag = rel.get("tag_name") or ""
            asset = next((a for a in rel.get("assets", [])
                          if a.get("name", "").startswith("EM26-Save-Editor") and a.get("name", "").endswith(".zip")
                          and str(a.get("browser_download_url", "")).startswith(DOWNLOAD_PREFIX)), None)
            digest = str((asset or {}).get("digest") or "")
            result.update({
                "latest": tag.lstrip("vV"), "newer": version_tuple(tag) > version_tuple(VERSION),
                "notes": str(rel.get("body") or "")[:20000], "url": str(rel.get("html_url") or ""),
                "asset": asset and {"url": asset["browser_download_url"], "size": asset.get("size", 0),
                                    "sha256": digest[7:] if digest.startswith("sha256:") else ""}})
        except Exception as e:  # offline, rate limited, no release yet
            result["error"] = f"{type(e).__name__}"
        try:
            news = json.loads(fetch(NEWS_URL))
            result["news"] = [n for n in news if isinstance(n, dict) and n.get("id")][:20] if isinstance(news, list) else []
        except Exception:
            pass
        _cache.update(time=time.time(), result=result)
        return result


def can_install(here):
    """A git checkout (the developer's own copy) is updated with git, never by overwriting files."""
    return not os.path.isdir(os.path.join(here, ".git"))


def install(here, info):
    """Download the release zip, verify it, keep a copy of the current program, and replace the program files.
    Returns the folder holding the previous version."""
    asset = info.get("asset") if info else None
    if not info or not info.get("newer") or not asset:
        raise UpdateError("There is no newer version to install.")
    if not str(asset["url"]).startswith(DOWNLOAD_PREFIX):
        raise UpdateError("The update does not come from the official project page.")
    data = fetch(asset["url"], limit=MAX_DOWNLOAD, timeout=120)
    if asset.get("sha256") and hashlib.sha256(data).hexdigest() != asset["sha256"].lower():
        raise UpdateError("The download is damaged (checksum mismatch). Nothing was changed.")
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise UpdateError("The download is not a valid zip file. Nothing was changed.")
    roots = sorted((n for n in zf.namelist() if n.endswith("editor.py") and n.count("/") <= 1), key=len)
    if not roots:
        raise UpdateError("The update does not contain the editor. Nothing was changed.")
    prefix = roots[0][:-len("editor.py")]
    staging = tempfile.mkdtemp(prefix="em26-update-")
    try:
        for name in zf.namelist():
            if not name.startswith(prefix) or name.endswith("/"):
                continue
            rel = name[len(prefix):]
            parts = rel.split("/")
            if not rel or ".." in parts or rel.startswith("/") or ":" in rel or parts[0] in KEEP:
                continue
            target = os.path.join(staging, *parts)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with zf.open(name) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
        for required in ("editor.py", "editor.html", "savefile.py", "updater.py"):
            if not os.path.isfile(os.path.join(staging, required)):
                raise UpdateError(f"The update is missing {required}. Nothing was changed.")
        for py in ("editor.py", "savefile.py", "updater.py"):
            try:
                py_compile.compile(os.path.join(staging, py), cfile=os.path.join(staging, py + ".check"), doraise=True)
            except py_compile.PyCompileError:
                raise UpdateError(f"{py} in the update is broken. Nothing was changed.")
            os.remove(os.path.join(staging, py + ".check"))
        # Keep the current program so the player can go back by hand.
        previous = os.path.join(here, "backup", f"program-{VERSION}")
        for root, _, files in os.walk(staging):
            for f in files:
                rel = os.path.relpath(os.path.join(root, f), staging)
                old = os.path.join(here, rel)
                if os.path.isfile(old):
                    os.makedirs(os.path.dirname(os.path.join(previous, rel)), exist_ok=True)
                    shutil.copy2(old, os.path.join(previous, rel))
        for root, _, files in os.walk(staging):
            for f in files:
                rel = os.path.relpath(os.path.join(root, f), staging)
                dest = os.path.join(here, rel)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                tmp = dest + ".new"
                shutil.copy2(os.path.join(root, f), tmp)
                os.replace(tmp, dest)
        _cache.update(time=0.0, result=None)
        return previous
    finally:
        shutil.rmtree(staging, ignore_errors=True)
