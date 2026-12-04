# Only stats the game gives a role can be added. Run from a temp folder: python test22.py <repo folder>
import sys, os, shutil, collections
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, sys.argv[1])
import editor as e

SAVES = os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow\NeuronaGames\EsportsManager\Save")
# The save slot to copy: EM26_TEST_SAVE, or the first slot found. Tests only ever change the copy.
src = os.environ.get("EM26_TEST_SAVE") or sorted(d.path for d in os.scandir(SAVES) if os.path.isfile(os.path.join(d.path, "SlotData.mpack")))[0]
SLOT = os.path.basename(src)
shutil.rmtree("t22", ignore_errors=True)
shutil.copytree(src, f"t22/Save/{SLOT}")
store = e.Store(os.path.abspath("t22/Save"))
save = store.load(SLOT)
stamp = lambda: str(save.stamp)

# 1. The role lists match what the game itself gives each role (most common stat set per role in the save)
sets = collections.defaultdict(collections.Counter)
for p in save.people:
    try:
        _, stats = e.stat_map(save, p)
    except Exception:
        continue
    sets[e.role_key(save, p)][tuple(sorted(stats))] += 1
for role, counter in sets.items():
    usual = list(counter.most_common(1)[0][0])
    assert sorted(e.ROLE_STATS[role]) == usual, (role, usual)
print("role lists match the game:", len(sets), "roles")

# 2. A person is only offered the missing stats of their own role
def first(role):
    return next(p for p in save.people if p["staff"] == (role != "player") and e.role_key(save, p) == role)
for role in sets:
    p = first(role)
    d = e.describe(save, p)
    allowed = set(e.ROLE_STATS[role])
    assert all(m["key"] in allowed for m in d["missing"]), (role, d["missing"])

# 3. Adding a stat the role does not have is refused (Analyst + AWP, player + Physiotherapy, CEO + Skill)
for role, stat in ((16, 1), ("player", 20), (512, 0)):
    p = next(p for p in save.people if p["staff"] == (role != "player") and e.role_key(save, p) == role
             and stat not in e.stat_map(save, p)[1])
    try:
        e.api_save(store, save, {"stamp": stamp(), "ref": p["ref"], "addStats": {str(stat): 10}})
        raise AssertionError(f"not refused: {role} + {e.NAMES[stat]}")
    except e.UserError as x:
        print("refused:", x)

# 4. Adding a stat the role does have still works
for p in save.people:
    if not p["staff"]:
        continue
    d = e.describe(save, p)
    if d["missing"]:
        key = d["missing"][0]["key"]
        e.api_save(store, save, {"stamp": stamp(), "ref": p["ref"], "addStats": {str(key): 12}})
        _, current = e.stat_map(save, save.person(p["ref"]))
        assert key in current
        print("added", e.NAMES[key], "to", p["nick"])
        break
else:
    print("no staff with a missing role stat in this save (nothing to add)")

print("ALL STAT RULE TESTS PASSED")
