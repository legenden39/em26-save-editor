# EM26 Save Editor

**A save editor for Esports Manager 2026 — by [JuiceZm](https://www.nexusmods.com/profile/JuiceZm)**

Edit your club, players, staff, money, transfers, sponsors, gear and much more in your Esports Manager 2026
saves. Runs on your own PC in its own window, makes a backup before every change, and refuses to save while the
game is running.

> Fan-made tool, not affiliated with Neurona Games. Always keep the automatic backups — use at your own risk.

## Features

- **Players and staff:** every attribute (with sliders), add missing stats, copy/paste stats between people,
  contracts and wages, potential, mood, status, reputation, transfer requests, wage demands, retirement plans.
  Create new players and staff, move or release anyone.
- **Club:** money and budgets, PR rating, ERS points, lineup and bench, map training and map pool, trophies,
  career settings, and resets for bankruptcy, inactivity and lawsuit warnings.
- **Market:** transfer list prices, add or remove listed players.
- **Sponsors and prizes:** sign or drop sponsors, objective progress and rewards, tournament prize pools.
- **Gear and shop:** equip any item, stock the best gear for free, boost gear bonuses, change shop prices.
- **Overview:** searchable, sortable tables of all players, teams and staff; edit any team.
- Team-wide training plan, bulk edits for the whole squad, and achievement progress in the save (Steam itself
  only unlocks an achievement when the game counts it).
- **Safety:** automatic backup before every save, one-click restore, and a check of the whole file before it is
  written.

Features marked **Experimental** in the editor work in the save file but have not been confirmed in the game yet.

## Install and start (Windows)

1. Download `EM26-Save-Editor-<version>.zip` from [Nexus Mods](https://www.nexusmods.com/games/esportsmanager2026)
   or from [GitHub Releases](https://github.com/legenden39/em26-save-editor/releases).
2. Extract it to a normal folder, for example `Documents\EM26-Save-Editor`.
   Not inside `Program Files` — the editor keeps its backups next to itself.
3. **Close Esports Manager 2026**, then double-click **`Start EM26 Save Editor.bat`**.

The editor opens in its own window (Chrome, Edge or Brave in app mode — no address bar). Close the window and the
editor stops by itself. Nothing to install: Python is included in the `python` folder.

If Windows shows a "Windows protected your PC" message, click **More info → Run anyway**. That happens with many
new downloads from the internet; the full source code is on GitHub.

## Linux and Steam Deck

The game runs through Proton; the editor finds saves inside the Proton folder (also on SD cards).
Extract the zip and run `./start-linux.sh` (needs `python3`, which SteamOS and most Linux systems have). On the
Steam Deck, use Desktop Mode. This is less tested than Windows — please report problems.

## Where are my saves?

The editor finds them by itself. If it cannot, open **Settings** in the editor and paste the folder:

- Windows: `%USERPROFILE%\AppData\LocalLow\NeuronaGames\EsportsManager\Save`
- Linux / Steam Deck: `~/.local/share/Steam/steamapps/compatdata/<number>/pfx/drive_c/users/steamuser/AppData/LocalLow/NeuronaGames/EsportsManager/Save`

## Backups

Before every save the editor copies your save to the `backup` folder next to the editor. Open **Backups** in the
editor to restore one with one click (the current file is backed up first). Never delete this folder while you
still need it.

## Updates

The editor checks GitHub for new versions when it starts and offers **Update now**. Updating keeps your backups and
settings, and the old version is kept in `backup/program-<version>`. You can turn the check off in **Settings**.

## Privacy

Everything runs locally on `127.0.0.1`. The only internet access is the optional update check to this project's
GitHub page, which sends no personal data.

## Problems?

- **"Close Esports Manager 2026"** — the game must be fully closed (not just in the menu) before saving.
- **"The game has saved since you opened the page"** — reload the editor window and try again.
- **Something looks wrong in the game** — restore the newest backup in **Backups**, then
  [report it](https://github.com/legenden39/em26-save-editor/issues) with what you changed.

## For developers

Pure Python standard library (3.10+) and one HTML page, no dependencies.

```
python editor.py                 # the real editor
python editor.py <copy>\Save     # test mode on a copy of a save folder (random port, no window)
python tools/build_release.py    # build dist/EM26-Save-Editor-<version>.zip
```

Never test on your real saves — copy a save folder first. Test scripts are in `tools/examples`.

## License

[MIT](LICENSE) © 2026 JuiceZm. Esports Manager 2026 and all related names belong to their owners.
