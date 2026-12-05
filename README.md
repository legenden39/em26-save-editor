<p align="center">
  <img src="docs/images/banner.png" alt="EM26 Save Editor by JuiceZm" width="100%">
</p>

<p align="center">
  <b>A free tool that changes your saved games in Esports Manager 2026.</b><br>
  Change money, players, staff, transfers, sponsors, gear and more, then keep playing.
</p>

<p align="center">
  <a href="https://github.com/legenden39/em26-save-editor/releases/latest"><b>Download</b></a>
  &nbsp;·&nbsp;
  <a href="https://www.nexusmods.com/esportsmanager2026/mods/130"><b>Nexus Mods page</b></a>
  &nbsp;·&nbsp;
  <a href="CHANGELOG.md">What's new</a>
  &nbsp;·&nbsp;
  <a href="https://github.com/legenden39/em26-save-editor/issues">Report a bug</a>
</p>

![The Start page of the editor](docs/images/start.png)

> [!WARNING]
> **Close the game before you save.**
> The editor will not save while Esports Manager 2026 is running.
>
> **A backup is made before every save.**
> A backup is a copy of your save from before the change. You can always go back.

## Download and install

### Windows

1. Download the file `EM26-Save-Editor-<version>.zip`:
   - from the **Files** tab on the [Nexus Mods page](https://www.nexusmods.com/esportsmanager2026/mods/130), or
   - from [GitHub Releases](https://github.com/legenden39/em26-save-editor/releases/latest).

   A **zip** is one file that holds many files packed together. You must unpack ("extract") it before you can use it.
2. Find the zip in your **Downloads** folder.
3. Right-click the zip and choose **Extract All…**, then click **Extract**.
   - Tip: you can pick a place you will remember, like `Documents`.
   - Do not put it in `Program Files`. The editor must be able to save backups next to itself.
4. Open the new folder. Then open the `EM26-Save-Editor` folder inside it.
5. Double-click **`Start EM26 Save Editor.bat`**.
   Windows may hide the `.bat` at the end, so it can show as `Start EM26 Save Editor`.

That is all. Python (the language the editor is written in) is included in the `python` folder,
so you do not need to install anything else.

> [!TIP]
> **Windows may ask if you trust the file.** If you see a blue box that says "Windows protected your PC",
> click **More info**, then **Run anyway**. This happens with many new files from the internet.
> All the code is public here on GitHub.

<details>
<summary><b>Steam Deck and Linux</b></summary>

1. On the Steam Deck, switch to **Desktop Mode** (Steam button → Power → Switch to Desktop).
2. Download the zip and extract it (right-click → Extract).
3. Open a terminal in the `EM26-Save-Editor` folder.
   In the Dolphin file manager you can press **Shift+F4**.
4. Type `./start-linux.sh` and press Enter.

This needs `python3`. SteamOS and most Linux systems already have it.
Linux is tested less than Windows, so please report problems.

</details>

## First start

- The editor opens in its own window. It looks like an app, not like a web page.
  If it cannot, it opens in your web browser instead. A black window may flash for a moment. That is normal.
- A short welcome tour shows you around. You can see it again in **Tools → Guide**.
- The editor finds your saves by itself. Pick the saved game you want in the **Save** list at the top.
- No saves in the list? Open **Tools → Settings**. Click **Find automatically**, or paste your save folder
  and click **Use this folder**. On Windows the folder is
  `C:\Users\<you>\AppData\LocalLow\NeuronaGames\EsportsManager\Save`.
- To stop the editor, just close its window.

## How to use it

1. Pick your saved game in the **Save** list at the top.
2. Change what you want.
3. Click **Save Changes** at the bottom (or press **Ctrl+S**).

The buttons on the Start page save at once. Changed your mind? Click **Undo** in the message that pops up.

| Menu | What you can do there |
|---|---|
| **Start** | Change club money (**+ $1M** or **Set amount**) and max out your whole squad in one click. See your squad and your newest backup. |
| **Squad** | Edit your players and staff: stats, contract, wage, potential, mood and more. Add a new player (the **Wonderkid** button fills in a 16-year-old talent) or new staff, swap starters and bench, and set the training plan. |
| **Club & Money** | Budgets, wages, club profile and logo, lineup, maps, your academy, career settings and resets, and a list of money in and out. |
| **Market** | The transfer list, and every player, team and staff member in the game. Edit any team. |
| **Sponsors** | Your sponsors and their goals, signing a new sponsor, and tournaments: prize money, name, city, country, LAN or online, tier and ERS fund. |
| **Gear** | The gear your team uses, a boost for it, and shop prices. |
| **Tools** | Change the whole squad at once, Backups, Settings, the Guide and What's new. |

<table>
  <tr>
    <td width="50%"><img src="docs/images/squad.png" alt="The Squad page"><br><sub><b>Squad:</b> edit a player's stats, contract and more.</sub></td>
    <td width="50%"><img src="docs/images/club.png" alt="The Club &amp; Money page"><br><sub><b>Club &amp; Money:</b> budgets, wages, profile, academy and maps.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/market.png" alt="The Market page"><br><sub><b>Market:</b> the transfer list and everyone in the game.</sub></td>
    <td width="50%"><img src="docs/images/sponsors.png" alt="The Sponsors page"><br><sub><b>Sponsors:</b> sponsor goals, rewards and tournament prizes.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/gear.png" alt="The Gear page"><br><sub><b>Gear:</b> equip the best gear and boost its bonuses.</sub></td>
    <td width="50%"><img src="docs/images/newplayer.png" alt="The New Player page with the Wonderkid button"><br><sub><b>New Player:</b> make your own player, or a Wonderkid in one click.</sub></td>
  </tr>
</table>

<details>
<summary><b>Known limits</b></summary>

- **The game works these out itself:** market value, the health bar and potential stars.
  They are not in the save, so they cannot be edited.
- **The game may change these back:** shop prices, ERS points and boosted gear.
  This can happen when the game loads the save or moves to a new day.
- **Conflictiveness:** a **high** number is good. At 10 or more, the player keeps troubles to themselves. Do not lower it.

</details>

## Backups

Before every save, the editor copies your save into the `backup` folder next to the editor.
For each saved game it keeps your very first original, plus the 10 newest backups.
Do not delete the `backup` folder while you still need it.

**How to restore a backup:**

1. Open **Tools → Backups**.
2. Find the backup with the date and time you want.
   Not sure which one? Click **What changed?** to see what is different in your save now.
3. Click **Restore** and confirm.

Your current save is backed up first, so you can always go back again.

![The Backups page with "What changed?" open](docs/images/backups.png)

## Updating

When a new version is out, the editor tells you at the top of the window.
Click **Update now**: the editor updates itself and restarts. Your backups and settings are kept,
and the old version is kept too, in `backup\program-<version>`.
You can check by hand, or turn the check off, in **Tools → Settings**.

Did you download a new version by hand instead? Copy the `backup` folder from your old editor folder into the new one.

## Help

<details>
<summary><b>Something went wrong?</b></summary>

| Problem | What to do |
|---|---|
| Nothing happens when I double-click the start file. | Make sure you extracted the zip first (step 3). Do not start it from inside the zip. Then try again. |
| "Please close Esports Manager 2026 completely and try again." | Quit the game fully, not just to its menu. Wait a few seconds, then save again. |
| "The game saved after you opened this page." | Click **Reload** next to the **Save** list to load the newest save. Then make your change again and save. |
| The **Save** list is empty. | Start the game once and save your career. Then open **Tools → Settings** and click **Find automatically**. |
| Something looks wrong in the game after a change. | Close the game. Open **Tools → Backups** and restore the newest backup. Then report it (see below). |
| I closed the editor window by mistake. | Double-click the start file again. Your saved changes are safe. |

</details>

<details>
<summary><b>How to report a bug</b></summary>

**Where:**

- the **Bugs** tab on the [Nexus Mods page](https://www.nexusmods.com/esportsmanager2026/mods/130?tab=bugs), or
- [GitHub Issues](https://github.com/legenden39/em26-save-editor/issues) (free GitHub account needed).

**Please tell me:**

1. Your editor version. It is shown at the bottom-left of the menu, for example `v0.9.1`.
2. What you clicked or changed.
3. What you expected to happen.
4. What happened instead. Copy any message you saw.
5. A screenshot, if you can. Press **Windows key + Shift + S** to take one.

Please do not upload your save file unless I ask for it. It contains your whole career.

</details>

<details>
<summary><b>Uninstall</b></summary>

1. Close the editor.
2. Delete the editor folder.

Want to keep your backups? Copy the `backup` folder somewhere else first.
The editor does not change anything else on your PC.

</details>

<details>
<summary><b>Privacy</b></summary>

The editor runs only on your own PC.
It only uses the internet to check GitHub for new versions and news.
It sends no personal data, and you can turn the check off in **Tools → Settings**.

</details>

<details>
<summary><b>For developers</b></summary>

Pure Python standard library (Python 3.12 or newer) and one HTML page. No dependencies.

```
python editor.py                     # the real editor
python editor.py <copy>\Save         # test mode on a copy of a save folder (random port, no window)
python tools/build_release.py        # build dist/EM26-Save-Editor-<version>.zip (Python included)
python tools/build_release.py --lite # build dist/EM26-Save-Editor-Lite-<version>.zip (no python folder)
```

- Tests are in `tools/examples`. Run them from a temporary folder outside the repo:
  `python <repo>\tools\examples\test10.py <repo>`, and so on up to `test27.py`.
  They copy a save slot from your game's save folder and only change the copy.
  Most of them take the slot folder from the environment variable `EM26_TEST_SAVE`;
  without it, and in the others, the first slot is used.
- How to make a release: [docs/release/RELEASING.md](docs/release/RELEASING.md)

</details>

## Credits

- Made by **JuiceZm** ([Nexus Mods profile](https://www.nexusmods.com/profile/JuiceZm)).
- Mod page: [EM26 Save Editor on Nexus Mods](https://www.nexusmods.com/esportsmanager2026/mods/130).
- A fan-made tool. Not affiliated with or endorsed by the makers of Esports Manager 2026.
  Esports Manager 2026 and all related names belong to their owners.

## License

Free and open source under the [MIT License](LICENSE).
