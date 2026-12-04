# Visual editor tests: sponsor tier letters, offline country flags (and later assets & upload).
# Run from a temp folder: python test23.py <repo folder>
import sys, os, re, json, shutil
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

# 2. Country fields exposed on all relevant API endpoints
people = e.api_people(save, "", "team")
assert people and all("country" in p and "full" in p for p in people)
first_p = e.describe(save, save.person(people[0]["ref"]))
assert "country" in first_p and "full" in first_p
club = e.api_club(save)
assert club.get("country") and club.get("tag")
assert club["lineup"] and all("country" in r for r in club["lineup"])
td = e.api_team_detail(save, club["tag"])
assert td.get("country") == club["country"]
tr = e.api_transfers(save)
assert tr["rows"] and all("country" in r for r in tr["rows"])

# 3. Every country present in the save maps to a real offline SVG flag in editor.html
iso_m = re.search(r"const COUNTRY_ISO = (\{.*?\});", html, re.S)
assert iso_m, "COUNTRY_ISO missing"
iso_map = json.loads(re.sub(r",\s*\}", "}", iso_m.group(1)))
flag_keys = set(re.findall(r"^\s+([A-Z]{2}):\s*\(\)\s*=>", html, re.M))
missing_iso = [c for c in sorted(save.countries) if c.lower() not in iso_map]
assert not missing_iso, f"countries missing from COUNTRY_ISO: {missing_iso}"
missing_svg = sorted({iso_map[c.lower()] for c in save.countries if iso_map[c.lower()] not in flag_keys})
assert not missing_svg, f"ISO codes missing from FLAG_SVG: {missing_svg}"
print("offline flags verified:", len(save.countries), "countries,", len(flag_keys), "SVG flag templates")

print("ALL VISUAL TESTS PASSED")
