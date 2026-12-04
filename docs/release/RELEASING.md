# How to release a new version

1. Set the new version in `updater.py` (`VERSION = "X.Y.Z"`).
2. In `CHANGELOG.md`, rename `## Unreleased` to `## X.Y.Z – short title` (add a new empty `## Unreleased` above).
3. Run all tests in `tools/examples` (from a temporary folder, on save copies).
4. Build: `python tools/build_release.py` → `dist/EM26-Save-Editor-X.Y.Z.zip` and `dist/release-notes-X.Y.Z.md`.
5. Commit, push, and create the GitHub release (the editor's update check reads it):
   `gh release create vX.Y.Z dist/EM26-Save-Editor-X.Y.Z.zip --title "X.Y.Z" --notes-file dist/release-notes-X.Y.Z.md`
6. Upload the same zip on Nexus Mods as the new main file, with the same version number.
7. Optional: tell everyone with a message in `news.json` (push it):
   `{"id": "X.Y.Z-out", "date": "YYYY-MM-DD", "title": "Version X.Y.Z is out", "text": "..."}`

The update check only works when the repository is public.
