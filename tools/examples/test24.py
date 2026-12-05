# GodPanel-inspired feature tests: player quick actions (and later sponsor quests, academy, tournaments).
# Run from a temp folder: python test24.py <repo folder>
import sys, os, re, shutil
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, sys.argv[1])
import editor as e

src = os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow\NeuronaGames\EsportsManager\Save\17382")
shutil.rmtree("t24", ignore_errors=True)
shutil.copytree(src, "t24/Save/17382")
store = e.Store(os.path.abspath("t24/Save"))
save = store.load("17382")
stamp = lambda: str(save.stamp)

# 1. Player quick actions: initial stat values exposed and resetting back to initial round-trips cleanly
p = next(x for x in save.people if not x["staff"] and x["team"] == save.tag)
d = e.describe(save, p)
assert d["stats"] and all("initial" in s and 0 <= s["initial"] <= 20 for s in d["stats"]), d["stats"][:3]
# Max stats then reset to initial game values
e.api_save(store, save, {"stamp": stamp(), "ref": p["ref"], "stats": {str(s["key"]): 20 for s in d["stats"]}})
d_max = e.describe(save, save.person(p["ref"]))
assert all(s["value"] == 20.0 for s in d_max["stats"])
e.api_save(store, save, {"stamp": stamp(), "ref": p["ref"], "stats": {str(s["key"]): s["initial"] for s in d_max["stats"]}})
d_rst = e.describe(save, save.person(p["ref"]))
assert all(s["value"] == s["initial"] for s in d_rst["stats"])
print("player quick reset verified for", p["nick"])

html = open(os.path.join(sys.argv[1], "editor.html"), encoding="utf-8").read()
assert "Reset stats to game values" in html and "function shiftIsoDate(" in html

# 2. Sponsor quests: Complete all and Claim (single objective, single sponsor, and all sponsors)
inc0 = e.api_income(save)
assert inc0["sponsors"], "expected active sponsors"
sp0 = inc0["sponsors"][0]
res_comp = e.api_sponsor_complete_all(store, save, {"stamp": stamp(), "sponsorId": sp0["id"]})
assert res_comp["count"] > 0
inc1 = e.api_income(save)
sp0_after = next(s for s in inc1["sponsors"] if s["id"] == sp0["id"])
assert all(g["done"] and not g["paid"] for g in sp0_after["goals"])
assert all(g["current"] == g["target"] for g in sp0_after["goals"] if g["target"] is not None)

# Claim a single money objective and verify Unallocated funds increase
money_goal = next(g for g in sp0_after["goals"] if g["reward"] == "money")
unalloc_before = save.doc.section(e.FINANCE).value[e.BUDGETS["unallocated"][0]].value
res_claim1 = e.api_sponsor_claim(store, save, {"stamp": stamp(), "key": money_goal["key"]})
assert res_claim1["claimed"] == 1 and res_claim1["moneyAdded"] == money_goal["value"]
unalloc_after = save.doc.section(e.FINANCE).value[e.BUDGETS["unallocated"][0]].value
assert unalloc_after == unalloc_before + money_goal["value"]

# Claim all remaining objectives on sp0 (including any item reward)
owned_before = {g["id"] for _, g, _ in e.gear_list(save, e.OWNED)}
res_claim_sp = e.api_sponsor_claim(store, save, {"stamp": stamp(), "sponsorId": sp0["id"]})
assert res_claim_sp["claimed"] == len(sp0_after["goals"]) - 1
owned_after = {g["id"] for _, g, _ in e.gear_list(save, e.OWNED)}
for g in sp0_after["goals"]:
    if g["reward"] == "item":
        assert g["value"] in owned_after, f"item reward {g['value']} not added to OWNED"

# Claim all across remaining sponsors, then confirm repeating raises UserError
res_claim_all = e.api_sponsor_claim(store, save, {"stamp": stamp()})
assert res_claim_all["claimed"] > 0
try:
    e.api_sponsor_claim(store, save, {"stamp": stamp()})
    raise AssertionError("expected UserError when nothing left to claim")
except e.UserError:
    pass
print("sponsor complete-all & claim verified:", res_claim_all["claimed"], "remaining objectives claimed")

assert "spCompleteAllBtn" in html and "spClaimAllBtn" in html
# Sponsor Complete all / Claim buttons carry the Experimental badge and clear confirmation + unfinished tooltip
assert re.search(r'id="spCompleteAllBtn"[^>]*>Complete all objectives<span class="expBadge" title="Experimental: not yet verified in game\.">Experimental</span></button>', html)
assert re.search(r'id="spClaimAllBtn"[^>]*unfinished[^>]*>Claim all rewards<span class="expBadge" title="Experimental: not yet verified in game\.">Experimental</span></button>', html)
assert '"Complete all", expBadgeEl()' in html
assert '"Claim all", expBadgeEl()' in html
assert '"Claim", expBadgeEl()' in html
assert "const confirmSponsorClaim = " in html
assert html.count("confirmSponsorClaim(") >= 3
assert "Unallocated budget" in html and "Gear added to inventory" in html and "unfinished objective" in html
assert html.count("including unfinished ones") >= 2 and "including if unfinished" in html
# PNG decode error message does not falsely mention JPG/WebP on server side
try:
    store.assets.save_custom("Players", "badb64", "!!!not-base64!!!")
    raise AssertionError("expected UserError on invalid base64")
except e.UserError as err:
    msg = str(err)
    assert "PNG" in msg and "JPG" not in msg and "WebP" not in msg, msg

# 3. Academy teams: listing, parent link, squad + staff + budgets + ERS editing
club = e.api_club(save)
acads = club["academies"]
assert len(acads) >= 20, len(acads)
acad_with_staff = next(a for a in acads if a["squad"] > 0 and a["staff"] > 0 and a["parentName"])
ad = e.api_team_detail(save, acad_with_staff["tag"])
assert ad["isAcademy"] is True
assert ad["parentTeam"] and ad["parentTeam"]["name"] == acad_with_staff["parentName"]
assert len(ad["lineup"]) == acad_with_staff["squad"]
assert len(ad["staff"]) == acad_with_staff["staff"]
# Verify parent links back to academy
parent_d = e.api_team_detail(save, ad["parentTeam"]["tag"])
assert parent_d["academyTag"] == ad["tag"]
# Edit academy budgets and ERS
e.api_save(store, save, {
    "stamp": stamp(),
    "teamTag": ad["tag"],
    "teamBudgets": {"transfer": 1234567},
    "teamFields": {"ers": 1550},
})
ad2 = e.api_team_detail(save, ad["tag"])
tb = next(b["value"] for b in ad2["budgets"] if b["key"] == "transfer")
assert tb == 1234567 and ad2["ers"] == 1550.0, (tb, ad2["ers"])
print("academy squad/staff/budgets/ERS verified on", ad["name"], "(parent:", ad["parentTeam"]["name"] + ")")

assert 'data-sub="finAcademy"' in html and 'id="teamStaffList"' in html

# 4. Extra tournament fields: name, city, country, LAN/online, tier, ERS fund
inc_t = e.api_income(save)
t0 = inc_t["tournaments"][0]
assert all(k in t0 for k in ("name", "city", "country", "isLan", "tier", "tierLabel", "ersFund")), t0
e.api_save(store, save, {
    "stamp": stamp(),
    "tournamentEdits": {
        str(t0["key"]): {
            "name": "Copenhagen Major Test",
            "city": "Copenhagen",
            "country": "Denmark",
            "isLan": not t0["isLan"],
            "tier": 2,
            "ersFund": 750,
        }
    }
})
t0_after = next(t for t in e.api_income(save)["tournaments"] if t["key"] == t0["key"])
assert t0_after["name"] == "Copenhagen Major Test"
assert t0_after["city"] == "Copenhagen" and t0_after["country"] == "Denmark"
assert t0_after["isLan"] == (not t0["isLan"])
assert t0_after["tier"] == 2 and t0_after["tierLabel"] == "Major"
assert t0_after["ersFund"] == 750
assert t0_after["id"] == t0["id"]  # internal ID preserved

# Reject invalid tournament tier & ERS fund
for bad in ({"tier": 99}, {"ersFund": -5}, {"country": "Atlantis"}):
    try:
        e.api_save(store, save, {"stamp": stamp(), "tournamentEdits": {str(t0["key"]): bad}})
        raise AssertionError(f"expected UserError for {bad}")
    except e.UserError:
        pass
print("tournament extra fields verified:", t0_after["name"], t0_after["place"], t0_after["tierLabel"], "ERS", t0_after["ersFund"])

print("ALL GODPANEL FEATURE TESTS PASSED")
