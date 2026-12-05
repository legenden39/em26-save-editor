# UI contract for editor.html: structure the redesign relies on. Run: python test21.py <repo folder>
import os, re, sys
sys.stdout.reconfigure(encoding="utf-8")

html = open(os.path.join(sys.argv[1], "editor.html"), encoding="utf-8").read()

# Menu: exactly these 7 items, in this order, and nothing else uses the nav class
nav = re.findall(r'<button class="nav[^"]*" id="(\w+)"', html)
assert nav == ["goStart", "goSquad", "goClub", "goMarket", "goSponsors", "goGear", "goTools"], nav

# Every view in VIEWS exists, and every menu entry points at known views
views = re.findall(r'"(\w+View)"', re.search(r"const VIEWS = \[(.*?)\];", html, re.S).group(1))
for v in views:
    assert f'id="{v}"' in html, v
menu = re.search(r"const MENU = \{(.*?)\};", html, re.S).group(1)
for v in re.findall(r'"(\w+View)"', menu):
    assert v in views, v

# Look: cyan/lime colours, one theme only, logo and credit
for colour in ("#080b10", "#0e131b", "#121822", "#00d4ff", "#a3e635"):
    assert colour in html.lower(), colour
assert "data-theme" not in html and "color theme" not in html.lower() and "data-set-theme" not in html
assert "JuiceZm" in html and "https://www.nexusmods.com/profile/JuiceZm" in html
assert 'rel="icon" type="image/svg+xml" href="data:image/svg+xml' in html

# Nothing loaded from outside (the server serves only this file)
assert not re.search(r'<(script|link|img)[^>]+(src|href)="(https?:)?//', html)

# Icons, toasts and the Tools page
assert "const TOPIC_ICONS" in html and "function toast(" in html and 'id="toasts"' in html
assert 'id="toolsView"' in html
for tool in ("goBulk", "goBackups", "goFolder", "goGuide", "goWhatsNew"):
    assert re.search(rf'class="toolCard" id="{tool}"', html), tool

# Things that must survive the redesign
for keep in ('id="newsBanner"', 'id="updateBanner"', 'id="folderView"', 'id="backupView"', 'id="save"',
             'id="dirtyBadge"', 'lifeline("ping")', 'lifeline("bye")'):
    assert keep in html, keep

# Start page (money, max squad, squad chips, newest backup, instant save with Undo)
for i in ("startView", "startMoney", "startAddMillion", "startSetAmount", "startMaxSquad",
          "startPickPlayer", "startSquadChips", "startBackup"):
    assert f'id="{i}"' in html, i
assert "function instantSave(" in html and 'api("restore"' in html
assert re.search(r'goStart: \["startView"\]', html)
assert re.search(r'goStart"\)\.onclick = guard\(openStart\)', html)
start = html[html.index('<div id="startView"'):]
start = start[:start.index("<!--")]
assert "expBadge" not in start  # core actions carry no Experimental badge
assert "const help = " in html and "helpTip" in html

# Squad page: grouped list on the left, the person on the right, swap picker for the lineup
for i in ("squadView", "squadList", "squadSearch", "squadWorld", "squadRows", "squadDetail", "squadActions",
          "squadNewPlayer", "squadNewStaff", "swapPicker"):
    assert f'id="{i}"' in html, i
assert 'data-tab="players"' in html and 'data-tab="training"' in html
assert 'id="lists"' not in html and 'class="rosterBox"' not in html and "personView" not in html
assert "function squadGroups(" in html and "function openSwap(" in html
assert re.search(r'goSquad: \["squadView"', html)

# Training plan: starters and bench in their own groups, with one focus for the whole group
for i in ('id="trainGroupStarters"', 'id="trainGroupBench"', "Same focus for whole group"):
    assert i in html, i
assert 'id="trainBody"' not in html

# Only the role's own stats can be added: no free "Add stat" list
assert 'id="addSelect"' not in html and 'id="addButton"' not in html

# Market: transfer list and everyone in the game behind one page with four tabs
market = html[html.index('id="marketView"'):html.index("<!-- /marketView -->")]
for t in ("transfers", "players", "teams", "staff"):
    assert f'data-tab="{t}"' in market, t
assert 'id="transfersView"' in market and 'id="overviewView"' in market
assert 'id="ovTabs"' not in html and 'id="goOverview"' not in html and 'id="goTransfers"' not in html

# Club & Money, Sponsors and Gear open with a short intro
for v, nxt in (("financesView", "incomeView"), ("incomeView", "gearView"), ("gearView", "marketView")):
    part = html[html.index(f'id="{v}"'):html.index(f'id="{nxt}"')]
    assert 'class="pageIntro"' in part and 'class="cardHead"' in part, v

# Loading and empty states. The Experimental badges were removed everywhere (Dec 2026)
assert "expBadge" not in html and "Experimental" not in html
assert "is-loading" in html and "loadTimer" in html
for core in ('<label for="total">', "Starting lineup &amp; bench"):
    i = html.index(core)
    assert "expBadge" not in html[i:i + 300], core
assert not re.search(r'<button class="nav[^>]*>(?:(?!</button>).)*expBadge', html, re.S)
for empty in ("No money in or out recorded yet.", "Nobody on your team gets a wage yet.", "No backups yet."):
    assert empty in html, empty

# Icons, page intros and help with the real allowed ranges; inputs carry the same min/max
assert "const TOPIC_ICONS" in html and "const icon = " in html and "const FIELD_RANGE" in html
assert html.count('class="pageIntro"') >= 12, html.count('class="pageIntro"')
for rng in ("0–100", "0–20", "1–20", "2,000,000,000", "10–100", "0–3,000", "0–10,000,000", "0–10,000"):
    assert rng in html, rng
for wid in ("signWage", "cWage", "sWage", "bWage"):
    assert re.search(rf'id="{wid}"[^>]*max="10000000"', html), wid
assert 'id="trAddPrice" type="number" min="0" max="2000000000"' in html

# Achievements are gone
assert "achievementsview" not in html.lower() and "goachievements" not in html.lower()

# Guide, What's new and the welcome tour describe the new menu
for i in ('id="guideView"', 'id="whatsNewView"', 'id="replayTourBtn"', '"em26_tour_done"'):
    assert i in html, i
assert "close the game" in html.lower()
guide = html[html.index('<div id="guideView"'):html.index("<!-- TOOLS -->")]
assert "Overview" not in guide
assert "Academy" in guide
assert "achievement" not in guide.lower()

print("ALL UI CONTRACT TESTS PASSED")
