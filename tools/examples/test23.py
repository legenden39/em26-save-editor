# Visual editor tests: sponsor tier letters (and later flags, assets, upload). Run from a temp folder: python test23.py <repo folder>
import sys, os, shutil
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, sys.argv[1])
import editor as e

src = os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow\NeuronaGames\EsportsManager\Save\17382")
shutil.rmtree("t23", ignore_errors=True)
shutil.copytree(src, "t23/Save/17382")
store = e.Store(os.path.abspath("t23/Save"))
save = store.load("17382")

# 1. Sponsor tier mapping matches game enum Tier: 0=D .. 4=S
assert e.TIER_LABELS == ("D", "C", "B", "A", "S"), e.TIER_LABELS
inc = e.api_income(save)
all_sponsors = inc["sponsors"] + inc["availableSponsors"]
assert all_sponsors, "expected sponsors in save"
for s in all_sponsors:
    assert "tier" in s and "tierLabel" in s, s
    assert s["tierLabel"] == e.TIER_LABELS[s["tier"]], s
print("sponsor tiers verified:", len(all_sponsors), "sponsors")

html = open(os.path.join(sys.argv[1], "editor.html"), encoding="utf-8").read()
assert "S-Tier (highest)" in html and "D-Tier" in html
assert "Tier 4" not in html
assert "function tierBadge(" in html
print("ALL VISUAL TESTS PASSED")
