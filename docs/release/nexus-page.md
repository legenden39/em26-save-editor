# Nexus page checklist

Everything to fill in when the mod page is made or updated on Nexus Mods.
The description itself is in `nexus-description.bbcode`; the upload steps are in `RELEASING.md`.

## Basics
- **Name:** EM26 Save Editor
- **Category:** Utilities (or Miscellaneous if Utilities does not exist for this game)
- **Version:** the same as `VERSION` in `updater.py`, for example 0.9.0
- **Summary (short text under the title):** A free save editor for Esports Manager 2026. Edit your squad, money,
  sponsors, academy and more, with photos, flags and a backup before every save.
- **Language:** English

## Files tab
- **Main file:** `dist/EM26-Save-Editor-X.Y.Z.zip`, category "Main files", version X.Y.Z.
- **File description:** Windows: extract and double-click "Start EM26 Save Editor.bat". Python is included.
  Steam Deck / Linux: run ./start-linux.sh.
- Old versions go to "Old files" when a new one is uploaded.

## Requirements
- **Nexus requirements:** none. The editor does NOT need BepInEx or the EM26 ModKit.
- **Off-site requirements:** none on Windows (Python is in the zip). Steam Deck / Linux needs python3, which SteamOS has.
- **DLC:** none.

## Permissions and credits
The code is under the MIT licence, which already lets anyone copy, change and share it. The Nexus settings should
not promise less than that, or the page contradicts the LICENSE file. Settings that match MIT:
- Other user's assets: all assets belong to the author or are free to use
- Upload permission: allowed, with credit
- Modification permission: allowed, with credit
- Conversion permission: allowed, with credit
- Asset use permission: allowed, with credit
- Assets in mods that are sold: the author's choice (MIT allows it)
- Assets in mods that earn donation points: allowed, with credit
- AI modification and training: allowed (MIT does not forbid it)
- Forks / parallel versions: allowed, with credit
- **Author notes:** "MIT licence. Credit JuiceZm and link back to this page."
- **File credits:** "Includes Python 3.13 (python.org, PSF licence). Country flags drawn for the editor."
- **Donation points:** the author's choice.

If the author wants stricter rules (like asking first before re-uploads), the LICENSE file must change too.

## Tags
Pick the ones Nexus offers that fit:
- Utilities for Players
- Quality of Life
- User Interface
- Cheating (it is a save editor; being honest here avoids reports)
- English

Do NOT use any multiplayer tag. The editor is single-player only.
No adult tags.

**Generative AI usage** (required, and moderators act on undisclosed AI use):
- Mod Content: **AI-Generated** (the code and UI were mostly written with Claude and Gemini).
- Media: **AI-Generated** (the banner and the page text were made with AI).

## Images
- **Header image (banner):** `branding/export/nexus-header.png` (1920 × 560, made for Nexus: the title and buttons Nexus
  draws on top land on the empty bottom part). Source: `branding/nexus-header.svg`.
- **Main image / thumbnail:** `branding/export/juicezm-avatar-dark.png` (512 × 512) or a screenshot.
- **Screenshots (aim for 6–10):** Start page, Squad page with photos and flags, a player with the quick buttons,
  the photo popover, Sponsors with S/A/B/C/D tiers, the Academy tab, the Backups page, the welcome tour.
  Use a save without private names in it.

## Changelog tab
Copy the bullet list from `dist/release-notes-X.Y.Z.md` into the version's changelog on Nexus.

## While the GitHub repo is private
- No GitHub links in the Nexus text: they would show "404" to players.
- The editor's own "Update now" check uses GitHub releases, so it finds nothing yet. Players update by downloading
  the new zip from Nexus and extracting it over the old folder. Backups and settings are kept.
- When the repo goes public: add the GitHub link back under Credits, make a GitHub release with the same zip, and
  the in-editor update works again.
