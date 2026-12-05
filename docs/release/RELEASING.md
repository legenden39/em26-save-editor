# How to release a new version

1. Set the new version in `updater.py` (`VERSION = "X.Y.Z"`).
2. In `CHANGELOG.md`, rename `## Unreleased` to `## X.Y.Z – short title` (add a new empty `## Unreleased` above).
3. Run all tests in `tools/examples` (from a temporary folder, on save copies).
4. Commit and push.
5. Tag the version and push the tag. GitHub builds the zip and publishes the release by itself
   (`.github/workflows/release.yml`; the editor's update check reads it):
   `git tag vX.Y.Z && git push origin vX.Y.Z`
   Follow it on the Actions tab. It stops if the tag does not match `VERSION` or the changelog has no `## X.Y.Z`.
   To try the build without releasing: Actions → Release → Run workflow, then download the zip under Artifacts.
   By hand instead: `python tools/build_release.py`, then
   `gh release create vX.Y.Z dist/EM26-Save-Editor-X.Y.Z.zip --title "X.Y.Z" --notes-file dist/release-notes-X.Y.Z.md`
6. Download the zip from the GitHub release and upload the same file on Nexus Mods as the new main file, with the same version number.
7. Optional: tell everyone with a message in `news.json` (push it):
   `{"id": "X.Y.Z-out", "date": "YYYY-MM-DD", "title": "Version X.Y.Z is out", "text": "..."}`

The update check only works when the repository is public.
