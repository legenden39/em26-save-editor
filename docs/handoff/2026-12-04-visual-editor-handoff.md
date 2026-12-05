# Hand-over: make the desktop editor more visual (inspired by GodPanel)

Status: idea agreed, NOT designed or built yet. Nothing in this file is code.

## Decisions so far (JuiceZm)
- Finish the desktop editor first. An in-game app (BepInEx, C#) is a separate project for later.
- Take inspiration from the GodPanel mod (nexusmods.com/esportsmanager2026/mods/2), do not copy its layout.
  Keep what our editor already does better (no install, automatic backups, Undo, bulk edit).
- Wanted:
  - player and staff photos, team logos, sponsor logos and tournament logos shown in the editor
  - country flags next to players, staff and teams
  - sponsor tier shown as a letter (S/A/B/C/D) instead of "Tier 4"
  - upload your own photo for a player (and others); it should also show in the game
- Open question, not answered yet: which GodPanel features to add now. Proposal:
  1. Academy squad, staff, finances and ERS
  2. Player quick buttons: Max attributes, reset to game values, contract dates ± days/years
  3. Sponsor quests: Complete all / Claim
  4. More tournament fields: name, city, country, LAN/online, tier, ERS fund
  Later or never: more than 3 training maps (Experimental), "Wonderkid" creation, rebuilding tournament brackets (in-game only).

## Facts found on the author's PC
- Images are plain PNG files from Steam Workshop packs:
  `C:\Program Files (x86)\Steam\steamapps\workshop\content\2749950\<id>\<Type>\<key>.png`
  - Types and keys: `Players/<nick>.png`, `Staffs/<name>.png`, `Teams/<team name>.png`,
    `Sponsors/<sponsor id>.png` (e.g. `117.png` = G FUEL), `Tournaments/<name>.png`.
  - Main packs: 3790789526 "EM26 Face Megapack" (players, staff), 3790790555 "EM26 Logo Megapack"
    (teams, sponsors, tournaments). Several packs overlap; the game reads them in some priority order (unknown).
  - Each pack has a `workshop.json` (`"kind": "Images"`).
- The game's own folder for custom images (empty now, GodPanel likely writes here):
  `%USERPROFILE%\AppData\LocalLow\NeuronaGames\EsportsManager\CustomAssets\{Players,Staffs,Teams,Sponsors,Tournaments}`
  Writing a PNG here should make it show in game. To verify on a test install. "Default photo" = remove our file
  (move it to a backup, never delete).
- The game logs `No player photo '<nick>', loading default` in `Player.log` when a photo is missing.
- Players without the Workshop packs have no photos: the editor must look fine without images.
- Countries in the save are English names (128 in the test save, e.g. "Denmark"), not codes.
  Flags are not loose files; the editor must ship its own small flag set (e.g. flag-icons, MIT) with a name→ISO map.
- Sponsor tier in the save is an int 0–4 (`editor.py` around line 1304 and 1330, field 5).
  **Confirmed: 0=D, 1=C, 2=B, 3=A, 4=S.** Source: the game's IL2CPP metadata
  (`EsportsManager_Data\il2cpp_data\Metadata\global-metadata.dat`) declares the tier enum right after
  `DataSponsors` as `D, C, B, A, S`, followed by `SponsorStatus` = `Available, Unavailable, AwaitingResponse,
  ContractSigned`. Status 0 = Available is already known to be right, so declaration order = value order.
  The same file also lists `SponsorType` names (Hardware, Peripherals, Infrastructure, Apparel, Consumables,
  Lifestyle, Betting, Culture, Onboarding, Automotive, Hygiene, Logistic, …) if the editor needs type labels.
- The game has multiplayer (folder `EM2026-MULTIPLAYER-CrashLogs`). Keep the editor single-player only.

## Which image wins when several sources have one (researched 4 Dec 2026)
Not fully confirmed: the game code is IL2CPP and the order is not visible without decompiling. What is known:
- **Between Workshop packs: the first one read wins, probably in ascending Workshop id order (oldest item first).**
  Evidence: the iamgri mod's install guide (`iamgri mod - Installation Guide.md` in the game folder, section 4) says the
  game reads "Custom Images" and "Real images" before the "EM26 Face Megapack", so their older photos cover the newer
  ones. Their ids (3788254489, 3789999343) are lower than the Face Megapack's (3790789526). It could also be
  subscription order; both give the same result on the author's PC.
  Image packs installed here, lowest id first: 3787082475 tournament icons, 3788254489 Custom Images,
  3789995397 World Updated images, 3789999343 Real images, 3790789526 EM26 Face Megapack,
  3790790555 EM26 Logo Megapack, 3842401654 ASSETS UPDATE - NOVEMBER 2026, 3845742917 Laterano team logos.
  A pack is an image pack when its `workshop.json` has `"kind": "Images"`; other kinds (Database, Tactics, mods) have no pictures.
- **CustomAssets:** the game knows it as its own source (metadata has `CustomAssets`, `OnCustomAssetsChanged`,
  `isCustom`, `TryLoadStaffOverrideByName`), so it is meant for user overrides. Whether it beats the Workshop packs is
  not proven. Proposed rule for the editor: CustomAssets first, then Workshop packs by ascending id. Check once in game:
  put a test PNG for a player who also has a Workshop photo into `CustomAssets\Players\<nick>.png` and see which one shows.
- **The iamgri mod (BepInEx) has its own pictures** in the game folder: `BepInEx\emskin\photos`, `teamlogos`, `logos`,
  `staff`, `images`, `badges`, `trophies`. They only apply when that mod is installed and it may swap photos at runtime
  (kit follows club). Treat them as optional and lowest priority, or ignore them in the first version.
- Default files the game uses when nothing is found are inside Unity bundles, not loose files: the editor needs its
  own placeholder (initials or a silhouette).

## Project rules (must follow)
- `editor.py` is a Python stdlib server; `editor.html` is one plain-JS page with helpers `el()`, `api()`,
  `guard()`, `status()`, `toast()`, `help()`, `icon()`. No external libraries, no internet at runtime.
- UI text is English. Talk to JuiceZm in Danish.
- Never write the author's email anywhere.
- Test only on COPIES of saves; never delete backups.
- Tests: `python <repo>\tools\examples\testNN.py <repo>` for NN = 10…22, run from a temp folder outside the repo.
- Commit only, never push. Achievements were removed and must not be mentioned.

## Git state (4 Dec 2026)
- Branch `claude/guide-tour-18e719` has two commits not yet in `main`:
  `279e328` Guide, What's new and welcome tour; `dafb6a2` Add MIT license.
- Local `main` is 2 commits behind `origin/main` (034427b release prep, b48a24e README without achievements)
  and 15 ahead. Merge `origin/main` into `main` before any push; expect conflicts in README.md / CHANGELOG.md.
