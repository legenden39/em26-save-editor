"""Build the release zip that players download from Nexus Mods and GitHub.

    python tools/build_release.py          (main file, Python included)
    python tools/build_release.py --lite   (no Python: for players who have Python 3.12+ installed)

Makes dist/EM26-Save-Editor-<version>.zip with the program, a bundled Python for Windows (the official "embeddable"
package from python.org, so players install nothing) and the start files. Also writes dist/release-notes-<version>.md
(this version's CHANGELOG section) and prints the sha256. The version comes from updater.VERSION.
--lite makes dist/EM26-Save-Editor-Lite-<version>.zip instead: the same program without the python/ folder, so it has
no .exe, .dll or zip inside the zip (Nexus quarantines those until a person checks them).

Release contract (updater.py depends on it): GitHub release tag v<version>, one asset named
EM26-Save-Editor-<version>.zip, program files inside one top folder.
"""
import hashlib, io, os, re, shutil, sys, urllib.request, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
import updater

VERSION = updater.VERSION
TOP = "EM26-Save-Editor"
PROGRAM = ["editor.py", "editor.html", "savefile.py", "updater.py", "CHANGELOG.md", "README.md", "READ ME FIRST.txt", "LICENSE"]
OPTIONAL = ["branding"]  # included when present (logo, icon)
SKIP_DIRS = {"export"}  # branding/export: images for the Nexus page, not needed by the program
# The bundled Python for Windows. Pinned: python.org only publishes the embeddable package for some versions (newer
# 3.13 security releases have none), and the checksum makes sure the download is exactly the file we tested with.
PY = "3.13.15"
PY_SHA256 = "d1f04d990aee1253d8569e8e5104e30fa9f5fa830899f14843448872d936a2cf"
PY_URL = f"https://www.python.org/ftp/python/{PY}/python-{PY}-embed-amd64.zip"
CACHE = os.path.join(ROOT, ".build-cache")
DIST = os.path.join(ROOT, "dist")

START_WINDOWS = r"""@echo off
rem Starts the EM26 Save Editor in its own window. Close the window to stop it.
cd /d "%~dp0"
if exist "python\pythonw.exe" (
  start "" "python\pythonw.exe" "editor.py"
  exit /b
)
rem No Python in this folder (Lite download): use the Python installed on this PC.
where pyw >nul 2>nul && (
  start "" pyw -3 "editor.py"
  exit /b
)
where pythonw >nul 2>nul && (
  start "" pythonw "editor.py"
  exit /b
)
echo Python was not found on this PC.
echo Install Python 3.12 or newer from https://www.python.org/downloads/
echo or download the main file on Nexus Mods, which has Python built in.
pause
"""

START_LINUX = """#!/bin/sh
# Starts the EM26 Save Editor (Linux / Steam Deck). Needs python3, which these systems normally have.
cd "$(dirname "$0")"
exec python3 editor.py "$@"
"""


def embeddable_python():
    """Download (once) and return the bytes of the official Windows embeddable Python matching this Python."""
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, os.path.basename(PY_URL))
    if not os.path.isfile(path):
        print("Downloading", PY_URL)
        req = urllib.request.Request(PY_URL, headers={"User-Agent": "EM26-Save-Editor-build"})
        with urllib.request.urlopen(req, timeout=120) as r, open(path + ".part", "wb") as f:
            shutil.copyfileobj(r, f)
        os.replace(path + ".part", path)
    data = open(path, "rb").read()
    if hashlib.sha256(data).hexdigest() != PY_SHA256:
        os.remove(path)
        sys.exit(f"The downloaded {os.path.basename(PY_URL)} has the wrong checksum. Nothing was built; try again.")
    zipfile.ZipFile(io.BytesIO(data)).testzip()
    return data


def changelog_section(version):
    text = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    m = re.search(rf"^## {re.escape(version)}\b.*?$(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        sys.exit(f"CHANGELOG.md has no section '## {version}'. Add one before releasing.")
    return m.group(1).strip() + "\n"


def main():
    lite = "--lite" in sys.argv[1:]
    for f in PROGRAM:
        if not os.path.isfile(os.path.join(ROOT, f)):
            sys.exit(f"Missing {f}")
    notes = changelog_section(VERSION)
    py = None if lite else zipfile.ZipFile(io.BytesIO(embeddable_python()))
    os.makedirs(DIST, exist_ok=True)
    out = os.path.join(DIST, f"{TOP}{'-Lite' if lite else ''}-{VERSION}.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in PROGRAM:
            z.write(os.path.join(ROOT, f), f"{TOP}/{f}")
        for d in OPTIONAL:
            base = os.path.join(ROOT, d)
            for folder, dirs, files in os.walk(base):
                dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
                for f in files:
                    full = os.path.join(folder, f)
                    z.write(full, f"{TOP}/" + os.path.relpath(full, ROOT).replace(os.sep, "/"))
        z.writestr(f"{TOP}/Start EM26 Save Editor.bat", START_WINDOWS.replace("\n", "\r\n"))
        info = zipfile.ZipInfo(f"{TOP}/start-linux.sh")
        info.external_attr = 0o755 << 16
        z.writestr(info, START_LINUX)
        for item in (py.infolist() if py else []):
            data = py.read(item)
            if re.fullmatch(r"python\d+\._pth", item.filename):
                # The program lives one folder above python/: put it on the import path.
                data = data.rstrip(b"\r\n") + b"\r\n..\r\n"
            z.writestr(f"{TOP}/python/{item.filename}", data)
    with open(os.path.join(DIST, f"release-notes-{VERSION}.md"), "w", encoding="utf-8") as f:
        f.write(notes)
    digest = hashlib.sha256(open(out, "rb").read()).hexdigest()
    print(f"Built {os.path.relpath(out, ROOT)} ({os.path.getsize(out) / 1e6:.1f} MB), "
          + ("no Python (Lite)" if lite else f"Python {PY}"))
    print("sha256", digest)
    if lite:
        print("Upload it on Nexus as an Optional file with the same version. It is not a GitHub release asset.")
        return
    print(f"Release: tag v{VERSION}, asset {os.path.basename(out)}, notes dist/release-notes-{VERSION}.md")


if __name__ == "__main__":
    main()
