# Changelog

All notable changes to the EM26 Save Editor. The newest version is at the top.

## Unreleased

### Added
- Player & staff photos and team, sponsor, and tournament logos loaded offline from the game's `CustomAssets` folder (highest priority) and Steam Workshop image packs (ascending Workshop ID order), with clean monogram fallbacks when no packs are installed.
- Built-in offline SVG country flags next to players, staff, and teams across Start, Squad, Club & Money, Market, and Tournaments (covering all 128+ countries in the game with zero internet calls).
- Custom image upload (`Upload photo` / `Upload logo`) for players, staff, teams, sponsors, and tournaments — converted to PNG in-browser and saved to `CustomAssets` so custom images also appear in the game, with non-destructive `Reset to default` (moves replaced files to backup, never deletes).
- Player quick actions: "Reset to game values" restores stats to their earliest recorded value in the save, and quick contract date shift buttons (`-1y`, `-30d`, `+30d`, `+1y`, `+2y`) adjust contract start/end dates in one click.
- Sponsor quest quick actions: "Complete all" and "Claim" per objective, per sponsor, or across all active sponsors (money rewards go to Unallocated funds; gear rewards are added to owned inventory).
- Academy management: new **Academy** tab in Club & Money showing your club's academy and a searchable directory of all academy teams in the save, plus staff management and parent/academy shortcuts on Team Detail.
- Extra tournament fields: edit tournament name, city, country, format (LAN/Online), tier (`Major`, `T1`–`T4`), and ERS fund directly under Sponsors → Tournaments.
- New Start page: club money with "+ $1M" and "Set amount", "Max whole squad", your squad at a glance and the newest backup. These buttons save at once, and the message that pops up has an Undo button.
- Small "?" tips that explain a field and its allowed range. Number fields now stop values outside the range the game allows (stats 0–20, PR 0–100, budgets up to 2,000,000,000, wages up to 10,000,000, potential 10–100 %, ERS 0–3,000).
- A short intro at the top of every page, and a moving bar while a page loads.
- Guide and welcome tour rewritten for the new menu: getting started, backups, where your saves are, what each menu item does, known limits and About.
- Clear messages when a list is empty (no wages, no ledger entries, no tournaments, no shop items).
- New Squad page: your starters, bench and staff in one list (with role and average stat), search the whole game, "+ New player" / "+ New staff", and the person editor beside it. "Make starter" and "Move to bench" ask who to swap with and save at once, with Undo.
- Training plan split into Starters and Bench, each with a "Same focus for whole group" row.
- New Market page: the transfer list and every player, team and staff member in the game, on four tabs.

### Fixed
- Picking an attribute a player already trains with that trainer now swaps the two, so the plan can always be saved.
- Only the stats a role really has in the game can be added. For example, an Analyst can no longer be given AWP. The CEO's stats now match the game.

### Changed
- Sponsor tiers now display as color-coded letter badges (`S`, `A`, `B`, `C`, `D`) matching the game, instead of `Tier 4`–`Tier 0`.
- New short menu with icons: Start, Squad, Club & Money, Market, Sponsors, Gear and Tools. Bulk edits, backups, settings, guide and what's new live on the Tools page; the training plan and new player/staff are in Squad.
- One colour style that matches the JuiceZm logo (the theme switcher is gone).
- Club & Money, Sponsors and Gear have a short intro, icons on their tabs and cards, and "?" tips with the allowed ranges.
- Messages now also pop up in the bottom-right corner.
- Club money, stats, Max whole squad and the lineup no longer carry an "Experimental" badge.
- Shorter save messages: "Saved. A backup was made first." instead of the full backup path.

### Added
- **What's New** page displaying the formatted changelog, accessible from the sidebar and by clicking the version badge at the bottom of the menu.
- **Guide** page covering safety rules, automatic backups and restore, save folder locations, menu overview, Experimental badges, and known limitations.
- First-start 4-step **Welcome Tour** (skippable, stored in `localStorage`, and replayable anytime from Guide).
- **Experimental** badges on features not yet verified in game.

### Changed
- Translated the entire editor UI, error messages, and console output to English.
- Redesigned the editor in the Tactical Broadcast style with the JuiceZm Voltage Crest logo, inline SVG favicon, multi-size Windows icon (`branding/icon.ico`), and refined spacing, tables, loading indicator, and empty states.

## 0.9.0 – first public preview

### Added
- Opens in its own app window (Chrome, Edge or Brave) and closes by itself when you close the window.
- Finds your saved games automatically on Windows, Linux and Steam Deck. If it cannot, pick the folder on the
  Settings page; the editor remembers it.
- Checks for new versions and can update itself with one click. Your backups and settings are kept.
- Players and staff: all attributes, add missing stats, copy/paste stats, contracts, wages, potential, mood,
  status, reputation, transfer requests, wage demands and retirement plans.
- Club: money and budgets, PR rating, ERS points, lineup and bench, map training and map pool, trophies,
  career settings, and resets for bankruptcy, inactivity and lawsuit warnings.
- Market: transfer list prices, add or remove listed players, move or release any player.
- Sponsors and prizes, gear and shop (including gear bonus boost), training plan, overview of all
  players, teams and staff, new players and staff.
- Automatic backup before every save, with one-click restore.
