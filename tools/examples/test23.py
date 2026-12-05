# Visual editor tests: sponsor tier letters, offline country flags, Workshop + CustomAssets images.
# Run from a temp folder: python test23.py <repo folder>
import sys, os, re, json, base64, shutil, threading, urllib.request, urllib.error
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
assert club.get("country") and club.get("tag") and "logoKey" in club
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

# 4. AssetCatalog priority order, pack filtering, path traversal protection, and HTTP serving
PNG_A = b"\x89PNG\r\n\x1a\nAAAAAAAA"
PNG_B = b"\x89PNG\r\n\x1a\nBBBBBBBB"
PNG_C = b"\x89PNG\r\n\x1a\nCCCCCCCC"
ws_mock = os.path.abspath("t23/mock_ws")
custom_mock = os.path.abspath("t23/CustomAssets")
for rel, data in [
    ("100/workshop.json", b'{"kind":"Images","name":"Older Pack"}'),
    ("100/Players/s1mple.png", PNG_A),
    ("100/Teams/Vitality.png", PNG_A),
    ("200/workshop.json", b'{"kind":"Images","name":"Newer Pack"}'),
    ("200/Players/s1mple.png", PNG_B),
    ("200/Players/ZywOo.png", PNG_B),
    ("200/Sponsors/117.png", PNG_B),
    ("300/workshop.json", b'{"kind":"Tactics","name":"Not Images"}'),
    ("300/Players/ignored.png", PNG_B),
]:
    p = os.path.join(ws_mock, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(data)
os.makedirs(os.path.join(custom_mock, "Players"), exist_ok=True)
open(os.path.join(custom_mock, "Players", "ZywOo.png"), "wb").write(PNG_C)

old_ws = os.environ.get("EM26_WORKSHOP_DIR")
try:
    # 4a. Empty/no-Workshop mode works cleanly
    os.environ["EM26_WORKSHOP_DIR"] = "none"
    store.assets.refresh()
    m_empty = store.assets.manifest()
    assert m_empty["packs"] == []
    assert "zywoo" in m_empty["custom"]["Players"]
    assert "s1mple" not in m_empty["available"]["Players"]

    # 4b. Mock Workshop + CustomAssets priority: CustomAssets > lower Workshop ID > higher Workshop ID
    os.environ["EM26_WORKSHOP_DIR"] = ws_mock
    store.assets.refresh()
    m = store.assets.manifest()
    assert [p["id"] for p in m["packs"]] == ["100", "200"], m["packs"]
    p_s1mple, src_s1mple = store.assets.resolve("Players", "s1mple")
    assert src_s1mple == "workshop" and open(p_s1mple, "rb").read() == PNG_A  # pack 100 beats pack 200
    assert store.assets.source_of("Players", "s1mple") == ("workshop", "Older Pack")
    assert m["sources"]["Players"]["s1mple"] == 0 and m["packs"][0]["name"] == "Older Pack"
    p_zywoo, src_zywoo = store.assets.resolve("Players", "zywoo")
    assert src_zywoo == "custom" and open(p_zywoo, "rb").read() == PNG_C  # CustomAssets beats pack 200
    assert store.assets.source_of("Players", "zywoo") == ("custom", None)
    assert store.assets.source_of("Players", "nobody_at_all") == (None, None)
    assert store.assets.resolve("Players", "ignored") == (None, None)  # Tactics pack ignored
    assert store.assets.resolve("Players", "../workshop") == (None, None)  # path traversal blocked
    assert store.assets.resolve("BadType", "s1mple") == (None, None)

    # 4c. HTTP endpoint auth & serving
    srv = e.make_server(store, 0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{srv.server_port}"
        try:
            urllib.request.urlopen(f"{base}/api/asset?type=Players&key=s1mple")
            raise AssertionError("expected 403 without token")
        except urllib.error.HTTPError as err:
            assert err.code == 403
        with urllib.request.urlopen(f"{base}/api/asset?type=Players&key=s1mple&token={e.TOKEN}") as r:
            assert r.status == 200 and r.read() == PNG_A
        with urllib.request.urlopen(f"{base}/api/asset?type=Players&key=ZywOo&token={e.TOKEN}") as r:
            assert r.status == 200 and r.read() == PNG_C
        req = urllib.request.Request(f"{base}/api/assets", headers={"X-Token": e.TOKEN})
        with urllib.request.urlopen(req) as r:
            jm = json.loads(r.read())
            assert jm["hasAssets"] and "117" in jm["available"]["Sponsors"]
            assert jm["labels"]["Players"]["zywoo"] == "ZywOo"

        # 4d. Upload custom PNG, replace it (backs up old), copy an existing Workshop PNG, then reset (backs up replaced)
        def post_json(path, payload):
            req = urllib.request.Request(
                f"{base}{path}",
                data=json.dumps(payload).encode("utf-8"),
                headers={"X-Token": e.TOKEN, "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())

        PNG_1 = b"\x89PNG\r\n\x1a\n1111111111111111"
        PNG_2 = b"\x89PNG\r\n\x1a\n2222222222222222"
        st, res1 = post_json("/api/assetUpload", {
            "type": "Players", "key": "s1mple",
            "data": "data:image/png;base64," + base64.b64encode(PNG_1).decode(),
        })
        assert st == 200 and res1["ok"] and "s1mple" in res1["manifest"]["custom"]["Players"]
        with urllib.request.urlopen(f"{base}/api/asset?type=Players&key=s1mple&token={e.TOKEN}") as r:
            assert r.read() == PNG_1  # custom overrides Workshop PNG_A

        st, res2 = post_json("/api/assetUpload", {
            "type": "Players", "key": "s1mple",
            "data": base64.b64encode(PNG_2).decode(),
        })
        assert st == 200 and res2["backup"] and os.path.isfile(res2["backup"])
        assert open(res2["backup"], "rb").read() == PNG_1  # previous custom backed up, never deleted
        with urllib.request.urlopen(f"{base}/api/asset?type=Players&key=s1mple&token={e.TOKEN}") as r:
            assert r.read() == PNG_2

        st, res3 = post_json("/api/assetReset", {"type": "Players", "key": "s1mple"})
        assert st == 200 and res3["backup"] and os.path.isfile(res3["backup"])
        assert open(res3["backup"], "rb").read() == PNG_2  # reset moved custom to backup
        assert "s1mple" not in res3["manifest"]["custom"]["Players"]
        with urllib.request.urlopen(f"{base}/api/asset?type=Players&key=s1mple&token={e.TOKEN}") as r:
            assert r.read() == PNG_A  # reverted cleanly to Workshop pack 100

        # Copy an existing Workshop photo (s1mple) onto a player with no photo (newplayer), then overwrite with custom (ZywOo)
        st, res_cp1 = post_json("/api/assetCopy", {
            "type": "Players", "key": "newplayer", "sourceType": "Players", "sourceKey": "s1mple",
        })
        assert st == 200 and res_cp1["ok"] and "newplayer" in res_cp1["manifest"]["custom"]["Players"]
        with urllib.request.urlopen(f"{base}/api/asset?type=Players&key=newplayer&token={e.TOKEN}") as r:
            assert r.read() == PNG_A
        st, res_cp2 = post_json("/api/assetCopy", {
            "type": "Players", "key": "newplayer", "sourceType": "Players", "sourceKey": "zywoo",
        })
        assert st == 200 and res_cp2["backup"] and open(res_cp2["backup"], "rb").read() == PNG_A
        with urllib.request.urlopen(f"{base}/api/asset?type=Players&key=newplayer&token={e.TOKEN}") as r:
            assert r.read() == PNG_C
        post_json("/api/assetReset", {"type": "Players", "key": "newplayer"})

        # Invalid uploads & resets rejected
        for bad in [
            ("/api/assetUpload", {"type": "Players", "key": "s1mple", "data": base64.b64encode(b"not-a-png-at-all!!").decode()}),
            ("/api/assetUpload", {"type": "Players", "key": "../evil", "data": base64.b64encode(PNG_1).decode()}),
            ("/api/assetUpload", {"type": "BadType", "key": "s1mple", "data": base64.b64encode(PNG_1).decode()}),
            ("/api/assetReset", {"type": "Players", "key": "s1mple"}),
        ]:
            try:
                post_json(*bad)
                raise AssertionError(f"expected 400 for {bad}")
            except urllib.error.HTTPError as err:
                assert err.code == 400
        print("custom image upload & non-destructive reset verified")
    finally:
        srv.shutdown()
        srv.server_close()

    # 4d. Real Workshop discovery (if installed on this machine) returns ascending ID order
    os.environ.pop("EM26_WORKSHOP_DIR", None)
    real_packs = e.workshop_image_packs()
    ids = [int(p["id"]) for p in real_packs if p["id"].isdigit()]
    assert ids == sorted(ids), ids
    print("asset catalog verified:", len(real_packs), "real Workshop image packs detected")
finally:
    if old_ws is None:
        os.environ.pop("EM26_WORKSHOP_DIR", None)
    else:
        os.environ["EM26_WORKSHOP_DIR"] = old_ws

# 5. Photo/logo controls UI contract: clickable avatar button with camera icon, popover with "Now showing",
#    grouped player action row without photo buttons, and Starter/Bench badge next to title
assert '<button type="button" class="avatar" id="pageAvatar" hidden></button>' in html
assert "avatarEditStripEl()" in html and 'className: "avatarEditStrip"' in html
assert "cameraBadgeEl()" in html and 'className: "camBadge"' in html
assert 'id="photoPopover"' in html and 'role="dialog"' in html
assert 'id="assetPickerModal"' in html and "function openAssetPicker(" in html and "async function copyExistingAsset(" in html
assert '"Now showing: "' in html
assert "Your own ${noun}" in html and "Workshop: ${pname}" in html and "No ${noun} (initials)" in html
assert "Choose ${noun}" in html and "Upload new ${noun}" in html and "Use the game's ${noun}" in html
assert "Also shows in the game. Your old ${noun} is kept in Backups." in html
assert "function editableLogoButton(" in html

# Starter/Bench badge sits next to the title, not in the action row
assert '<span class="statusBadge" id="titleBadge" hidden></span>' in html
assert 'setTitleBadge(me.starter ? "Starter" : "Bench"' in html

# Player action row has Stats & Lineup groups separated by a divider, and NO photo buttons or Starter pill
sa_m = re.search(r"function renderSquadActions\(\)\s*\{(.*?)\n\}", html, re.S)
assert sa_m, "renderSquadActions not found"
sa_body = sa_m.group(1)
assert '"Stats"' in sa_body and '"Lineup"' in sa_body and 'className: "actionSep"' in sa_body
assert '"Reset stats to game values"' in sa_body
for forbidden in ("Upload photo", "Replace photo", "Reset photo", "pickAndUploadAsset", "resetAssetToDefault", '"Starter"'):
    assert forbidden not in sa_body, f"{forbidden} should not be in renderSquadActions"
print("photo popover, grouped player actions & Starter badge verified")

print("ALL VISUAL TESTS PASSED")
