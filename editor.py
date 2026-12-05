"""Local save editor for Esports Manager 2026. Start: python editor.py"""
import base64, datetime, glob, json, os, re, secrets, shutil, subprocess, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.dont_write_bytecode = True
import updater
from savefile import EMPTY_DATE, Doc, FormatError, Raw, container_header, pack, pack_date, parse, raw_of, read_date, skip

HERE = os.path.dirname(os.path.abspath(__file__))


def find_save_root():
    """The game's save folder: EM26_SAVE_DIR if set, else Windows, else a Steam Proton prefix (Linux / Steam Deck)."""
    if os.environ.get("EM26_SAVE_DIR"):
        return os.path.abspath(os.environ["EM26_SAVE_DIR"])
    tail = os.path.join("AppData", "LocalLow", "NeuronaGames", "EsportsManager", "Save")
    if os.name == "nt":
        return os.path.join(os.environ.get("USERPROFILE", os.path.expanduser("~")), tail)
    home = os.path.expanduser("~")
    prefix = os.path.join("steamapps", "compatdata", "*", "pfx", "drive_c", "users", "steamuser", tail)
    libraries = [os.path.join(home, p) for p in (".steam/steam", ".local/share/Steam",
                                                 ".var/app/com.valvesoftware.Steam/.local/share/Steam")]
    libraries += glob.glob("/run/media/*") + glob.glob("/run/media/*/*") + glob.glob("/media/*/*")  # SD cards, drives
    hits = [h for lib in libraries for h in glob.glob(os.path.join(lib, prefix))]
    return max(hits, key=os.path.getmtime) if hits else os.path.join(home, tail)


SAVE_ROOT = find_save_root()
PORT = 8765
PING_SECONDS, CLOSE_GRACE_SECONDS = 10, 25  # the page pings; after a window closes, wait this long before stopping
BACKUPS_KEPT = 10  # pr. gemt spil, plus den allerførste

# ---------------------------------------------------------------- filens opbygning
# Fundet ved at sammenligne filen med spillets egne skærme og navne i EsportsManager.dll.
SQUAD, STAFF, TEAMS, GLOBALS, TRAINING, FINANCE = 9, 21, 10, 22, 23, 25
SPONSORS, TOURNAMENTS = 16, 51
PRICELIST, PRICELIST_ADDED, PRICELIST_FROZEN, PRICELIST_SUITOR, PRICELIST_ORIGINAL = 6, 36, 38, 39, 45
PRICELIST_ASKING, PRICELIST_LOANS = 55, 56
UNDISMISSABLE, FREEZE_AI_MONTHS, RELEASED_BANS, NEXT_LOAN_DATE, COMPATRIOTS_ONLY = 47, 50, 53, 54, 74
# LawsuitSaveData [daysSince, interval, thisYear, year, templates, verdicts], BankruptcySaveData og
# InactivitySaveData [stage, dato, karriere slut] (navne fra EsportsManager.dll).
LAWSUIT, BANKRUPTCY, INACTIVITY = 33, 40, 43
STANDINGS = 69
T_SPONSORS, TOUR_PRIZE = 17, 6
TOUR_NAME, TOUR_LAN, TOUR_TIER, TOUR_COUNTRY, TOUR_CITY, TOUR_LOGO, TOUR_ERS = 1, 3, 4, 9, 10, 21, 25
TOURNAMENT_TIERS = {0: "T1", 1: "T2", 2: "Major", 3: "T3", 4: "T4"}  # game enum TournamentType
T_RATING, T_PR, T_ERS, T_PREV_RANK = 7, 8, 13, 30
TEAM_BUDGETS = {"transfer": (9, "Transfer budget ($)"), "operational": (10, "Operational budget ($)"),
                "wage": (11, "Wage budget ($)"), "marketing": (12, "Marketing budget ($)")}
SHOP, OWNED, EQUIPPED, I_PRICE = 11, 14, 15, 6  # shop catalogue, owned items, equipped items; field 6 = price
# Team map familiarity per map (MapTraining in game). The file stores three identical maps: now, yesterday and a month
# ago. Which one is "now" is not proven, so the editor updates all three.
T_MAP_TRAINING = (31, 34, 35)
MAP_NAMES = ["Dust II", "Inferno", "Mirage", "Nuke", "Overpass", "Ancient", "Train", "Anubis", "Cache"]
GEAR_SLOTS = {1: "Mouse", 2: "Mousepad", 3: "Keyboard", 10: "Headset", 5: "Monitor", 6: "PC",
              7: "Chair", 9: "Desk", 8: "Drink", 4: "Bootcamp"}
BONUS_NAMES = ["Skill", "AWP", "Rifle", "Pistol", "Reaction", "Leader", "Creativity", "Teamwork", "Conflict",
               "Morale", "Loyalty", "Grenades", "Clutch", "Tactic", "Productivity", "Stress Resistance",
               "Perception", "Immunity", "Strength", "Endurance"]
VETO_MAPS = [("", "(none)"), ("dust", "Dust II"), ("inferno", "Inferno"), ("mirage", "Mirage"), ("nuke", "Nuke"),
             ("overpass", "Overpass"), ("ancient", "Ancient"), ("train", "Train"), ("anubis", "Anubis"), ("cache", "Cache")]
VETO_MAP_KEYS = {k for k, _ in VETO_MAPS}
SPONSOR_TYPES = ("Hardware Peripherals Infrastructure Apparel Consumables Lifestyle Finance Betting Culture "
                 "Onboarding Automotive Hygiene Logistics Media Travel").split()
TIER_LABELS = ("D", "C", "B", "A", "S")  # game enum Tier: 0=D .. 4=S
FINANCE_TYPES = ("Wages Transfer Rent Tickets Hotel Shop Contract Tournament Sponsor Participation "
                 "AnnualBonus Loan Lawsuit Stickers Academy").split()
T_TAG, T_NAME, T_LINEUP, T_SQUAD, T_STAFF = 0, 2, 14, 15, 16  # team fields
T_IS_ACADEMY, T_ACADEMY_NAME = 6, 41  # academy flag and parent's linked academy name
P_ID, P_NICK, P_FIRST, P_LAST, P_TEAM, P_RATING, P_CONTRACT, P_STATS, P_ROLE = 0, 1, 2, 3, 6, 9, 11, 14, 18
P_BENCH_WEEKS, P_BENCHED_SINCE = 30, 57
P_WANTS_TRANSFER, P_TRANSFER_EXPIRY, P_TRANSFER_REASON, P_RETIRED = 40, 41, 42, 43
P_WAGE_PENDING, P_WAGE_FIRE, P_WAGE_COOLDOWN, P_WAGE_PENALTY = 44, 45, 46, 47
P_WILL_RETIRE, P_RETIRE_MONTH, P_RETIRE_LETTER, P_RETIRE_BEFORE, P_RETIRE_LEFT = 48, 49, 50, 51, 52
P_EARLY_RETIRE, P_RETIRE_DATE = 53, 54
P_TITLE, P_POTENTIAL, P_WAGE_QUOTE, P_TRANSFER_LOCK, P_FIXED_POTENTIAL, P_CEILING = 55, 58, 60, 61, 62, 65
EMPTY_DATE_RAW = Raw(b"\xc7\x0c\xff" + EMPTY_DATE)
TRANSFER_REASONS = {0: "None", 1: "Bad streak", 2: "Prestige decline", 3: "Low morale",
                    4: "Ambition mismatch", 5: "Low loyalty"}
META_GAME_DATE = 10

CLUB_FIELDS = {  # key: (team field, label, type)
    "description": (5, "Description", "text"), "country": (3, "Country", "country"),
    "pr": (T_PR, "PR Rating (0-100)", "int100"),
    "trophies": (27, "Trophies", "int10k"), "achPoints": (47, "Achievement Points", "int10k"),
    "firstPick": (23, "First Pick Map", "vetomap"), "firstBan": (24, "First Ban Map", "vetomap"),
    "color": (18, "Primary Color", "color"), "color2": (25, "Secondary Color", "color"),
}
FIELDS = {  # key: (field, label, type)
    "first": (2, "First Name", "text"), "last": (3, "Last Name", "text"), "country": (5, "Country", "country"),
    "birth": (10, "Birth Date", "date"), "reputation": (9, "Reputation", "number"),
    "form": (22, "Form", "number"), "earnings": (27, "Career Earnings ($)", "number"),
    "bio": (20, "Bio", "longtext"),
}
SQUAD_ONLY = {"form", "earnings", "bio"}
CHOICES = {  # key: (path in person, label, options, players only)
    "role": ((18,), "Role", {0: "None", 1: "AWPer", 2: "Rifler"}, True),
    "role2": ((19,), "Secondary Role", {0: "None", 1: "Support", 2: "Lurker", 8: "Sniper"}, True),
    "igl": ((23,), "IGL", {0: "No", 1: "Yes"}, True),
    "mood": ((12, 0), "Mood", dict(enumerate(
        "Crushed Burnout Irritated Depressed Nervous Focused Calm Happy Motivated Charged".split())), False),
    "status": ((13, 0), "Status", dict(enumerate("Injured Sick Vacation OnEvent Active".split())), False),
    # Player reputation title (ReputationTier in game). Field 64 is the starting tier and is left untouched.
    "title": ((55,), "Reputation Title", dict(enumerate("NoName Novice Competitor Prodigy Decent Sensation WorldStar Superstar "
                                          "WorldElite Legend".split())), True),
}
BUDGETS = {"transfers": (4, "Transfers"), "wages": (0, "Wages"), "marketing": (2, "Marketing"),
           "operations": (3, "Operations"), "unallocated": (1, "Unallocated")}
STAFF_ROLES = {1: "Coach", 2: "Physiotherapist", 4: "Scout", 8: "Psychologist", 16: "Analyst",
               32: "PR Manager", 64: "CFO", 128: "Lawyer", 256: "Event Manager", 512: "CEO"}
NAMES = ["Skill", "AWP", "Rifle", "Pistol", "Grenades", "Creativity", "Clutch", "Tactic", "Leader", "Teamwork",
         "Morale", "Conflictiveness", "Productivity", "Stress Resistance", "Loyalty", "Reaction", "Perception",
         "Immunity", "Strength", "Endurance", "Physiotherapy", "Fitness", "Player Ability", "Evaluation",
         "Scouting", "Psychology", "Analysis", "Insight", "Public Relations", "Finance Management",
         "Legal Knowledge", "Contract Work", "Event Org", "Communication", "Financial Literacy", "Leadership",
         "Vision", "Delegation", "Public Image"]
COMMON_STAFF = [10, 11, 12, 13, 14, 17]
ROLE_STATS = {  # the stats the game gives each role (checked against 3 saves: 6,100+ players, 4,900+ staff)
    "player": list(range(20)),
    1: [0, 1, 2, 3, 4, 5, 6, 7] + COMMON_STAFF, 2: COMMON_STAFF + [20, 21], 4: COMMON_STAFF + [22, 23, 24],
    8: COMMON_STAFF + [25], 16: COMMON_STAFF + [26, 27], 32: COMMON_STAFF + [28], 64: COMMON_STAFF + [29],
    128: COMMON_STAFF + [30, 31], 256: COMMON_STAFF + [32], 512: COMMON_STAFF + [33, 34, 35, 36, 37, 38],
}
TRAINING_DEFAULT = {1: [1, 2, 6], 2: [2, 5, 6]}  # AWPer: AWP/Rifle/Clutch, Rifler: Rifle/Creativity/Clutch
ROLE_FLAG = {name: flag for flag, name in STAFF_ROLES.items()}
# Staff, der træner spillerne: (hvad de kan træne, hvor mange fokus-punkter en ny plan får, standardfokus)
TRAINERS = {1: (list(range(1, 8)), 3, None),           # coach: AWP .. Tactic (standard efter spillerens rolle)
            8: (list(range(9, 15)), 1, [9]),           # psykolog: Teamwork .. Loyalty
            2: (list(range(15, 20)), 3, [16, 15, 19])}  # fysio: Reaction .. Endurance


def group_of(key):
    if 8 <= key <= 14:
        return "Mental"
    return "Physical" if 15 <= key <= 19 else "Technical"


class UserError(Exception):
    pass


def game_running():
    if os.name == "nt":
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq EsportsManager.exe"], capture_output=True)
        return b"EsportsManager.exe" in r.stdout
    try:  # Linux / Steam Deck: the game runs as EsportsManager.exe under Proton
        return subprocess.run(["pgrep", "-f", "EsportsManager.exe"], capture_output=True).returncode == 0
    except FileNotFoundError:
        return False


def text_or_empty(node):
    return node.value if node.kind == "str" else ""


# ---------------------------------------------------------------- et indlæst gemt spil
class Save:
    def __init__(self, slot_id, stamp, doc, meta):
        self.slot_id, self.stamp, self.doc = slot_id, stamp, doc
        self.game_date = read_date(meta[META_GAME_DATE]) or datetime.date.today().isoformat()
        self.my_nick, self.team_name = meta[1].value, meta[6].value
        self.meta = meta
        self.index()

    def index(self):
        self._overview_cache = None
        d = self.doc
        teams = d.section(TEAMS).value
        self.team_idx = next((i for i, t in enumerate(teams) if t.value[T_NAME].value == self.team_name), None)
        if self.team_idx is None:
            raise UserError("Could not find your team in the save file.")
        self.tag = teams[self.team_idx].value[T_TAG].value
        self.team_words = {t.value[k].value for t in teams for k in (0, 1, 2) if t.value[k].kind == "str"}
        self.team_by_tag = {}  # hold-tag (som personerne bruger) -> hold-nummer
        for k in (0, 1, 2):
            for i, t in enumerate(teams):
                if t.value[k].kind == "str" and t.value[k].value:
                    self.team_by_tag.setdefault(t.value[k].value, i)
        self.countries = {t.value[3].value for t in teams if t.value[3].kind == "str" and t.value[3].value}
        self.people = []
        for s, width in ((SQUAD, 10), (STAFF, 19)):
            for i in range(d.count(s)):
                f = d.head(s, i, width)
                if f[5].kind == "str" and f[5].value:
                    self.countries.add(f[5].value)
                full = " ".join(x for x in (text_or_empty(f[P_FIRST]), text_or_empty(f[P_LAST])) if x)
                team = text_or_empty(f[P_TEAM])
                self.people.append({
                    "ref": f"{s}:{i}", "s": s, "i": i, "id": text_or_empty(f[P_ID]),
                    "nick": text_or_empty(f[P_NICK]) or full or "(unnamed)", "full": full, "team": team,
                    "country": text_or_empty(f[5]),
                    "staff": s == STAFF, "free": not team, "rating": f[P_RATING].value if f[P_RATING].kind == "int" else 0,
                    "role": STAFF_ROLES.get(f[P_ROLE].value, "") if s == STAFF else "",
                    "me": s == STAFF and text_or_empty(f[P_NICK]) == self.my_nick,
                })
        self.by_id = {p["id"]: p for p in self.people if p["id"]}

    def person(self, ref):
        try:
            s, i = (int(x) for x in ref.split(":"))
        except ValueError:
            raise UserError("Unknown person.")
        if s not in (SQUAD, STAFF) or not 0 <= i < self.doc.count(s):
            raise UserError("Unknown person.")
        return self.people[i if s == SQUAD else self.doc.count(SQUAD) + i]

    def team(self, index=None):
        return self.doc.section(TEAMS).value[self.team_idx if index is None else index].value

    def team_path(self, field, index=None):
        return (TEAMS, self.team_idx if index is None else index, field)

    def team_name_of(self, tag):
        i = self.team_by_tag.get(tag)
        return self.team(i)[T_NAME].value if i is not None else tag



# ---------------------------------------------------------------- læse og skrive
SETTINGS_FILE = os.path.join(HERE, "settings.json")


def read_settings():
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_settings(data):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def count_slots(folder):
    try:
        return sum(os.path.isfile(os.path.join(folder, d, "SlotData.mpack")) and
                   os.path.isfile(os.path.join(folder, d, "SlotMeta.mpack")) for d in os.listdir(folder))
    except OSError:
        return 0


def normalize_save_dir(path):
    """Turn a pasted path into the game's Save folder. Accepts the Save folder itself, one save slot inside it,
    or a parent (EsportsManager, NeuronaGames, LocalLow). Returns None when no saves are found there."""
    path = os.path.expandvars(os.path.expanduser(str(path).strip().strip('"').strip("'")))
    if not path:
        return None
    path = os.path.abspath(path)
    if os.path.isfile(path):  # someone picked SlotData.mpack itself
        path = os.path.dirname(path)
    for candidate in (path, os.path.dirname(path), os.path.join(path, "Save"),
                      os.path.join(path, "EsportsManager", "Save"),
                      os.path.join(path, "NeuronaGames", "EsportsManager", "Save")):
        if count_slots(candidate):
            return candidate
    return None


def initial_save_dir():
    """The folder the user chose earlier, if it still has saves; otherwise the automatic one."""
    chosen = read_settings().get("saveDir")
    if chosen and count_slots(chosen):
        return chosen
    return SAVE_ROOT


STEAM_APP_ID = "2749950"
ASSET_TYPES = ("Players", "Staffs", "Teams", "Sponsors", "Tournaments")
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
IMAGE_MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
INVALID_ASSET_KEY = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
MAX_ASSET_BYTES = 5 * 1024 * 1024


def discover_workshop_roots():
    """Find Steam Workshop content folders for Esports Manager 2026 (app 2749950)."""
    env = os.environ.get("EM26_WORKSHOP_DIR")
    if env is not None:
        env = env.strip()
        if not env or env.lower() == "none":
            return []
        return [os.path.abspath(env)] if os.path.isdir(env) else []
    steam_roots = []
    if os.name == "nt":
        for key in ("ProgramFiles(x86)", "ProgramFiles"):
            base = os.environ.get(key)
            if base:
                steam_roots.append(os.path.join(base, "Steam"))
    elif sys.platform == "darwin":
        steam_roots.append(os.path.expanduser("~/Library/Application Support/Steam"))
    else:
        for p in ("~/.local/share/Steam", "~/.steam/steam",
                  "~/.var/app/com.valvesoftware.Steam/.local/share/Steam"):
            steam_roots.append(os.path.expanduser(p))
    libraries = []
    seen_libs = set()
    for sr in steam_roots:
        if not os.path.isdir(sr):
            continue
        for lib in [sr]:
            norm = os.path.normcase(os.path.abspath(lib))
            if norm not in seen_libs:
                seen_libs.add(norm)
                libraries.append(os.path.abspath(lib))
        vdf = os.path.join(sr, "steamapps", "libraryfolders.vdf")
        if os.path.isfile(vdf):
            try:
                text = open(vdf, encoding="utf-8", errors="ignore").read()
                for raw in re.findall(r'"path"\s+"([^"]+)"', text):
                    lib = raw.replace("\\\\", "\\")
                    norm = os.path.normcase(os.path.abspath(lib))
                    if os.path.isdir(lib) and norm not in seen_libs:
                        seen_libs.add(norm)
                        libraries.append(os.path.abspath(lib))
            except OSError:
                pass
    roots = []
    for lib in libraries:
        ws = os.path.join(lib, "steamapps", "workshop", "content", STEAM_APP_ID)
        if os.path.isdir(ws):
            roots.append(ws)
    return roots


def workshop_image_packs(roots=None):
    """Return Workshop image packs (workshop.json kind=='Images') sorted by ascending Workshop ID."""
    roots = discover_workshop_roots() if roots is None else roots
    packs = []
    seen = set()
    for ws in roots:
        try:
            entries = os.listdir(ws)
        except OSError:
            continue
        for name in entries:
            full = os.path.join(ws, name)
            norm = os.path.normcase(os.path.abspath(full))
            if norm in seen or not os.path.isdir(full):
                continue
            meta_file = os.path.join(full, "workshop.json")
            if not os.path.isfile(meta_file):
                continue
            try:
                meta = json.loads(open(meta_file, encoding="utf-8", errors="replace").read())
            except (OSError, ValueError):
                continue
            if not isinstance(meta, dict) or meta.get("kind") != "Images":
                continue
            seen.add(norm)
            sort_num = int(name) if name.isdigit() else 10**18
            packs.append({"id": name, "name": str(meta.get("name") or name), "path": full, "_sort": (sort_num, name)})
    packs.sort(key=lambda p: p["_sort"])
    return [{"id": p["id"], "name": p["name"], "path": p["path"]} for p in packs]


def _scan_image_folder(folder):
    """Map lowercase stem -> full file path in folder (preferring .png over other extensions)."""
    found = {}
    if not os.path.isdir(folder):
        return found
    try:
        entries = sorted(os.listdir(folder))
    except OSError:
        return found
    for fn in entries:
        stem, ext = os.path.splitext(fn)
        ext_l = ext.lower()
        if not stem or ext_l not in IMAGE_EXTS or stem.lower().endswith((".7z", ".zip", ".rar", ".dll")):
            continue
        full = os.path.join(folder, fn)
        if not os.path.isfile(full):
            continue
        key = stem.lower()
        if key not in found or (ext_l == ".png" and not found[key].lower().endswith(".png")):
            found[key] = full
    return found


class AssetCatalog:
    """Offline index of CustomAssets + Steam Workshop image packs (CustomAssets first, then ascending Workshop ID)."""
    def __init__(self, store):
        self.store = store
        self.lock = threading.RLock()
        self.version = 0
        self.packs = []
        self.custom_map = {t: {} for t in ASSET_TYPES}
        self.workshop_map = {t: {} for t in ASSET_TYPES}
        self.workshop_pack = {t: {} for t in ASSET_TYPES}
        self._loaded = False

    def custom_dir(self):
        env = os.environ.get("EM26_CUSTOM_ASSETS_DIR")
        if env and env.strip():
            return os.path.abspath(env.strip())
        return os.path.join(os.path.dirname(os.path.abspath(self.store.root_dir)), "CustomAssets")

    def ensure(self):
        with self.lock:
            if not self._loaded:
                self.refresh()

    def refresh(self):
        with self.lock:
            cdir = self.custom_dir()
            custom_map = {t: _scan_image_folder(os.path.join(cdir, t)) for t in ASSET_TYPES}
            packs = workshop_image_packs()
            workshop_map = {t: {} for t in ASSET_TYPES}
            workshop_pack = {t: {} for t in ASSET_TYPES}
            # Ascending Workshop ID order: first pack with an image wins (matches the game).
            for idx, pack in enumerate(packs):
                for t in ASSET_TYPES:
                    for key, path in _scan_image_folder(os.path.join(pack["path"], t)).items():
                        if key not in workshop_map[t]:
                            workshop_map[t][key] = path
                            workshop_pack[t][key] = idx
            self.packs = packs
            self.custom_map = custom_map
            self.workshop_map = workshop_map
            self.workshop_pack = workshop_pack
            self.version += 1
            self._loaded = True

    def source_of(self, kind, key):
        """Return ('custom', None), ('workshop', pack_name), or (None, None)."""
        if kind not in ASSET_TYPES:
            return None, None
        k = str(key or "").strip().lower()
        if not k or "/" in k or "\\" in k or ".." in k:
            return None, None
        self.ensure()
        with self.lock:
            p = self.custom_map[kind].get(k)
            if p and os.path.isfile(p):
                return "custom", None
            p = self.workshop_map[kind].get(k)
            if p and os.path.isfile(p):
                idx = self.workshop_pack[kind].get(k)
                name = self.packs[idx]["name"] if idx is not None and 0 <= idx < len(self.packs) else ""
                return "workshop", name
        return None, None

    def resolve(self, kind, key):
        if kind not in ASSET_TYPES:
            return None, None
        k = str(key or "").strip().lower()
        if not k or "/" in k or "\\" in k or ".." in k:
            return None, None
        self.ensure()
        with self.lock:
            p = self.custom_map[kind].get(k)
            if p and os.path.isfile(p):
                return p, "custom"
            p = self.workshop_map[kind].get(k)
            if p and os.path.isfile(p):
                return p, "workshop"
        return None, None

    def manifest(self):
        self.ensure()
        with self.lock:
            avail = {t: sorted(set(self.custom_map[t]) | set(self.workshop_map[t])) for t in ASSET_TYPES}
            custom = {t: sorted(self.custom_map[t]) for t in ASSET_TYPES}
            labels = {}
            for t in ASSET_TYPES:
                lmap = {}
                for k in avail[t]:
                    p = self.custom_map[t].get(k) or self.workshop_map[t].get(k)
                    if p:
                        lmap[k] = os.path.splitext(os.path.basename(p))[0]
                labels[t] = lmap
            total = sum(len(v) for v in avail.values())
            return {
                "version": self.version,
                "hasAssets": total > 0,
                "total": total,
                "packs": [{"id": p["id"], "name": p["name"]} for p in self.packs],
                "custom": custom,
                "available": avail,
                "labels": labels,
                "sources": {t: dict(self.workshop_pack[t]) for t in ASSET_TYPES},
            }

    def _validate_key(self, kind, key):
        if kind not in ASSET_TYPES:
            raise UserError("Unknown image category.")
        clean = str(key or "").strip()
        if not clean or len(clean) > 120 or clean in (".", "..") or ".." in clean \
                or INVALID_ASSET_KEY.search(clean) or clean.endswith("."):
            raise UserError("This name contains characters that cannot be used as an image filename.")
        return clean

    def _backup_existing(self, kind, keys):
        """Move any existing custom image files matching keys (case-insensitive) to backup. Never deletes."""
        folder = os.path.join(self.custom_dir(), kind)
        if not os.path.isdir(folder):
            return []
        wanted = {str(k).strip().lower() for k in keys if str(k or "").strip()}
        if not wanted:
            return []
        moved = []
        bdir = os.path.join(self.store.backup_root(), "custom-assets", kind)
        for fn in sorted(os.listdir(folder)):
            stem, ext = os.path.splitext(fn)
            if ext.lower() not in IMAGE_EXTS or stem.lower() not in wanted:
                continue
            src = os.path.join(folder, fn)
            if not os.path.isfile(src):
                continue
            os.makedirs(bdir, exist_ok=True)
            dst = os.path.join(bdir, f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}-{fn}")
            shutil.move(src, dst)
            moved.append(dst)
        return moved

    def save_custom(self, kind, key, data_b64, alt_keys=()):
        clean = self._validate_key(kind, key)
        text = str(data_b64 or "").strip()
        if "," in text and text.lower().startswith("data:"):
            text = text.split(",", 1)[1]
        try:
            raw = base64.b64decode(text, validate=True)
        except Exception:
            raise UserError("The uploaded PNG data could not be decoded.")
        if len(raw) < 16 or not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            raise UserError("Only valid PNG images can be saved.")
        if len(raw) > MAX_ASSET_BYTES:
            raise UserError("The image is too large (maximum 5 MB).")
        with self.lock:
            folder = os.path.join(self.custom_dir(), kind)
            os.makedirs(folder, exist_ok=True)
            moved = self._backup_existing(kind, [clean, *alt_keys])
            target = os.path.join(folder, clean + ".png")
            if os.path.commonpath([os.path.abspath(folder), os.path.abspath(target)]) != os.path.abspath(folder):
                raise UserError("Invalid image path.")
            replace_file(target, raw)
            self.refresh()
            return {"ok": True, "type": kind, "key": clean, "path": target,
                    "backup": moved[-1] if moved else None, "manifest": self.manifest()}

    def copy_existing(self, kind, key, source_kind, source_key, alt_keys=()):
        """Copy an existing image from CustomAssets or a Workshop pack into CustomAssets for this person/team/logo."""
        clean = self._validate_key(kind, key)
        if source_kind not in ASSET_TYPES:
            raise UserError("Unknown source image category.")
        src_path, _ = self.resolve(source_kind, source_key)
        if not src_path:
            raise UserError("The selected image could not be found.")
        try:
            with open(src_path, "rb") as f:
                raw = f.read(MAX_ASSET_BYTES + 1)
        except OSError:
            raise UserError("The selected image could not be read.")
        if len(raw) > MAX_ASSET_BYTES:
            raise UserError("The image is too large (maximum 5 MB).")
        if len(raw) < 16 or not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            raise UserError("Only valid PNG images can be saved.")
        with self.lock:
            folder = os.path.join(self.custom_dir(), kind)
            os.makedirs(folder, exist_ok=True)
            moved = self._backup_existing(kind, [clean, *alt_keys])
            target = os.path.join(folder, clean + ".png")
            if os.path.commonpath([os.path.abspath(folder), os.path.abspath(target)]) != os.path.abspath(folder):
                raise UserError("Invalid image path.")
            replace_file(target, raw)
            self.refresh()
            return {"ok": True, "type": kind, "key": clean, "path": target,
                    "backup": moved[-1] if moved else None, "manifest": self.manifest()}

    def reset_custom(self, kind, key, alt_keys=()):
        clean = self._validate_key(kind, key)
        with self.lock:
            moved = self._backup_existing(kind, [clean, *alt_keys])
            if not moved:
                raise UserError("There is no custom image to reset.")
            self.refresh()
            return {"ok": True, "type": kind, "key": clean, "backup": moved[-1], "manifest": self.manifest()}


class Store:
    def __init__(self, root_dir, real=False):
        self.root_dir = root_dir
        self.real = real  # the player's own saves (not a test copy): check the game and keep backups next to the editor
        # "Find automatically" target. A test copy never switches over to the player's real saves.
        self.auto_dir = SAVE_ROOT if real else root_dir
        self.lock = threading.RLock()
        self.current = None
        self.assets = AssetCatalog(self)

    def save_dir_info(self):
        return {"path": self.root_dir, "slots": count_slots(self.root_dir), "auto": self.auto_dir,
                "custom": os.path.normcase(self.root_dir) != os.path.normcase(self.auto_dir)}

    def set_save_dir(self, path):
        """Switch to another save folder ("" = automatic). Remembered for the next start (real mode only)."""
        with self.lock:
            if str(path or "").strip():
                folder = normalize_save_dir(path)
                if not folder:
                    raise UserError("No saved games were found in that folder. Pick the folder that contains your "
                                    "save slots (it is usually called Save).")
            else:
                folder = self.auto_dir
            self.root_dir, self.current = folder, None
            self.assets.refresh()
            if self.real:
                settings = read_settings()
                if os.path.normcase(folder) == os.path.normcase(self.auto_dir):
                    settings.pop("saveDir", None)
                else:
                    settings["saveDir"] = folder
                write_settings(settings)
            return self.save_dir_info()

    def slots(self):
        found = []
        if not os.path.isdir(self.root_dir):
            return found
        for d in os.listdir(self.root_dir):
            data = os.path.join(self.root_dir, d, "SlotData.mpack")
            meta = os.path.join(self.root_dir, d, "SlotMeta.mpack")
            if os.path.isfile(data) and os.path.isfile(meta):
                with open(meta, "rb") as f:
                    m = parse(f.read()).value
                found.append({"id": d, "nick": m[1].value, "team": m[6].value, "time": os.path.getmtime(data)})
        return sorted(found, key=lambda s: -s["time"])

    def load(self, slot_id):
        with self.lock:
            if slot_id not in {s["id"] for s in self.slots()}:
                raise UserError("Unknown save slot.")
            folder = os.path.join(self.root_dir, slot_id)
            stamp = os.stat(os.path.join(folder, "SlotData.mpack")).st_mtime_ns
            c = self.current
            if not (c and c.slot_id == slot_id and c.stamp == stamp):
                with open(os.path.join(folder, "SlotData.mpack"), "rb") as f:
                    doc = Doc(f.read())
                with open(os.path.join(folder, "SlotMeta.mpack"), "rb") as f:
                    meta = parse(f.read()).value
                self.current = Save(slot_id, stamp, doc, meta)
            return self.current

    def save_stamp(self, slot_id):
        """Time stamp of a saved game's data file, so the page notices when the game saved again."""
        name = str(slot_id or "")
        path = os.path.join(self.root_dir, name, "SlotData.mpack")
        if not name or name in (".", "..") or name != os.path.basename(name) or not os.path.isfile(path):
            raise UserError("Unknown save slot.")
        return {"stamp": str(os.stat(path).st_mtime_ns)}

    def write(self, save, stamp, edits):
        """Verify, create backup and save. Returns the backup path."""
        with self.lock:
            if str(save.stamp) != str(stamp):
                raise UserError("The game saved after you opened this page. Click Reload to load the newest save, then make your change again.")
            if not edits:
                raise UserError("There are no changes to save.")
            self.check_game()
            try:
                new = save.doc.apply(edits)
            except FormatError as e:
                raise UserError(f"Verification of the new file failed ({e}). Nothing was saved.")
            target = os.path.join(self.root_dir, save.slot_id, "SlotData.mpack")
            backup = self.backup(save.slot_id)
            replace_file(target, new.data)
            save.doc, save.stamp = new, os.stat(target).st_mtime_ns
            save.index()
            return backup

    def is_real(self):
        return self.real

    def check_game(self):
        if self.is_real() and game_running():
            raise UserError("Please close Esports Manager 2026 completely and try again.")

    def backup_root(self):
        return os.path.join(HERE if self.is_real() else os.path.dirname(self.root_dir), "backup")

    def backup(self, slot_id):
        """Kopiér det gemte spil (data og oversigt) til backup-mappen. Returnerer stien."""
        source = os.path.join(self.root_dir, slot_id)
        folder = os.path.join(self.backup_root(), slot_id)
        os.makedirs(folder, exist_ok=True)
        name = f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}.mpack"
        path = os.path.join(folder, "SlotData-" + name)
        shutil.copy2(os.path.join(source, "SlotData.mpack"), path)
        if os.path.isfile(os.path.join(source, "SlotMeta.mpack")):
            shutil.copy2(os.path.join(source, "SlotMeta.mpack"), os.path.join(folder, "SlotMeta-" + name))
        files = sorted(f for f in os.listdir(folder) if f.startswith("SlotData-"))
        for old in files[1:-BACKUPS_KEPT]:  # den første (originalen) beholdes altid
            for f in (old, "SlotMeta-" + old[len("SlotData-"):]):
                if os.path.isfile(os.path.join(folder, f)):
                    os.remove(os.path.join(folder, f))
        return path

    def backup_files(self, slot_id):
        """{navn: (data-fil, oversigts-fil)} for alle backups af et gemt spil, også de gamle hele mapper."""
        root, found = self.backup_root(), {}
        folder = os.path.join(root, slot_id)
        if os.path.isdir(folder):
            for f in os.listdir(folder):
                if f.startswith("SlotData-") and f.endswith(".mpack"):
                    found[f"{slot_id}/{f}"] = (os.path.join(folder, f),
                                               os.path.join(folder, "SlotMeta-" + f[len("SlotData-"):]))
        if os.path.isdir(root):
            for d in os.listdir(root):
                data = os.path.join(root, d, "SlotData.mpack")
                if d.startswith(slot_id + "-") and os.path.isfile(data):
                    found[f"{d}/SlotData.mpack"] = (data, os.path.join(root, d, "SlotMeta.mpack"))
        return found

    def backups(self, slot_id):
        rows = []
        for name, (data, meta) in self.backup_files(slot_id).items():
            m = re.search(r"(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)(\d\d)", name)
            when = f"{m[3]}-{m[2]}-{m[1]} {m[4]}:{m[5]}:{m[6]}" if m else ""
            game_date = None
            if os.path.isfile(meta):
                try:
                    with open(meta, "rb") as f:
                        game_date = read_date(parse(f.read()).value[META_GAME_DATE])
                except Exception:
                    pass
            rows.append({"file": name, "sort": m.group(0) if m else "", "time": when, "gameDate": game_date,
                         "size": round(os.path.getsize(data) / 1e6, 1)})
        rows.sort(key=lambda r: r["sort"], reverse=True)
        if rows:
            rows[-1]["first"] = True
        return rows

    def restore(self, slot_id, name):
        """Læg en backup tilbage. Den nuværende fil tages som backup først."""
        with self.lock:
            files = self.backup_files(slot_id)
            if name not in files:
                raise UserError("Unknown backup.")
            self.check_game()
            data_path, meta_path = files[name]
            with open(data_path, "rb") as f:
                data = f.read()
            try:
                Doc(data)
            except Exception:
                raise UserError("The backup could not be read, so it was not restored.")
            meta = None
            if os.path.isfile(meta_path):
                with open(meta_path, "rb") as f:
                    meta = f.read()
            backup = self.backup(slot_id)
            folder = os.path.join(self.root_dir, slot_id)
            replace_file(os.path.join(folder, "SlotData.mpack"), data)
            if meta is not None:
                replace_file(os.path.join(folder, "SlotMeta.mpack"), meta)
            self.current = None
            return backup

    def backup_diff(self, slot_id, name):
        """What changed from a backup to the save as it is now."""
        with self.lock:
            files = self.backup_files(slot_id)
            if name not in files:
                raise UserError("Unknown backup.")
            data_path, meta_path = files[name]
            now = self.load(slot_id)
            try:
                with open(data_path, "rb") as f:
                    doc = Doc(f.read())
                meta = now.meta
                if os.path.isfile(meta_path):
                    with open(meta_path, "rb") as f:
                        meta = parse(f.read()).value
                old = Save(slot_id, 0, doc, meta)
            except (FormatError, UserError, IndexError, ValueError):
                raise UserError("The backup could not be read, so it cannot be compared.")
            return diff_saves(old, now)


def replace_file(target, data):
    temp = target + ".tmp"
    with open(temp, "wb") as fh:
        fh.write(data)
    os.replace(temp, target)


# ---------------------------------------------------------------- hvad der kan redigeres
def person_paths(save, p):
    """{nøgle: (sti, navn, type)} for de felter, personen faktisk har."""
    doc, base = save.doc, (p["s"], p["i"])
    f = doc.record(*base).value
    found = {}
    if f[P_NICK].kind == "str" and not p["me"]:  # your own name is also stored in SlotMeta
        found["nick"] = (base + (P_NICK,), "In-Game Name" if p["staff"] else "Nickname", "nick")
    for key, (index, label, kind) in FIELDS.items():
        if (key in SQUAD_ONLY and p["staff"]) or index >= len(f):
            continue
        n = f[index]
        if (kind in ("text", "longtext") and n.kind in ("str", "nil")) or (kind == "number" and n.kind == "int") \
                or (kind == "date" and read_date(n)) or (kind == "country" and n.kind == "str"):
            found[key] = (base + (index,), label, kind)
    for key, (steps, label, options, squad_only) in CHOICES.items():
        if (squad_only and p["staff"]) or steps[0] >= len(f):
            continue
        n = doc.node(base + steps)
        if n.kind in ("int", "bool") and int(n.value) in options:
            found[key] = (base + steps, label, "select")
    if not p["staff"] and len(f) > P_FIXED_POTENTIAL and f[P_FIXED_POTENTIAL].kind == "float":
        found["potential"] = (base + (P_FIXED_POTENTIAL,), "Potential / Ceiling (%)", "percent")
    c = f[P_CONTRACT].value
    if len(c) > 7:
        for key, index, label in (("start", 1, "Contract Start"), ("end", 2, "Contract End")):
            if read_date(c[index]):
                found[key] = (base + (P_CONTRACT, index), label, "date")
        history = c[7].value
        if history and history[0].value and history[0].value[-1].kind == "float":
            found["wage"] = (base + (P_CONTRACT, 7, 0, len(history[0].value) - 1), "Monthly Wage ($)", "money")
    return found


def stat_map(save, p):
    """(sti til kortet, {stat: (nøgle-node, værdi-node)})."""
    f = save.doc.record(p["s"], p["i"]).value
    if f[P_STATS].kind != "array" or not f[P_STATS].value or f[P_STATS].value[0].kind != "map":
        return None, {}
    m = f[P_STATS].value[0].value
    return (p["s"], p["i"], P_STATS, 0), {k.value: (k, v) for k, v in zip(m[::2], m[1::2])}


def role_key(save, p):
    if not p["staff"]:
        return "player"
    return save.doc.record(p["s"], p["i"]).value[P_ROLE].value


def field_info(save, key, n, label, kind):
    """Et felt, som siden viser det."""
    options = None
    if kind == "select":
        value, options = int(n.value), list(CHOICES[key][2].items())
    elif kind == "percent":
        value = round(n.value * 100)
    else:
        value = read_date(n) if kind == "date" else n.value if kind in ("text", "longtext", "nick", "country", "color", "vetomap") \
            else round(n.value)
        value = "" if value is None else value
        if kind == "country":
            options = [[c, c] for c in sorted(save.countries | {value} - {""})]
        elif kind == "vetomap":
            options = [[k, lbl] for k, lbl in VETO_MAPS]
            if value and value not in VETO_MAP_KEYS:
                options.append([value, value])
    return {"key": key, "label": label, "kind": kind, "value": value, "options": options}


def describe(save, p):
    doc = save.doc
    fields = []
    for key, (path, label, kind) in person_paths(save, p).items():
        info = field_info(save, key, doc.node(path), label, kind)
        info["tab"] = "contract" if key in ("start", "end", "wage") else "profile"
        fields.append(info)
    _, stats = stat_map(save, p)
    shown = []
    for key in sorted(stats):
        values = stats[key][1].value[0].value
        shown.append({"key": key, "name": NAMES[key] if key < len(NAMES) else f"Stat {key}",
                      "group": group_of(key), "value": round(values[-1].value, 1),
                      "initial": round(values[0].value, 1)})
    wanted = ROLE_STATS.get(role_key(save, p), [])
    # Only stats the game gives this role can be added; anything else could break the save in the game.
    missing = [{"key": k, "name": NAMES[k], "group": group_of(k), "suggested": True}
               for k in wanted if k not in stats]
    missing.sort(key=lambda m: m["key"])
    role = p["role"] if p["staff"] else ""
    mine = p["team"] == save.tag
    return {"ref": p["ref"], "nick": p["nick"], "full": p["full"], "country": p["country"],
            "team": p["team"], "teamName": save.team_name_of(p["team"]),
            "free": p["free"], "staff": p["staff"], "mine": mine, "role": role, "me": p["me"], "fields": fields,
            "stats": shown, "missing": missing, "gameDate": save.game_date, "training": player_training(save, p),
            "flags": player_flags(save, p),
            "signBlock": None if mine else sign_problem(save, p),
            "releaseBlock": release_problem(save, p, allow_any=not mine) if not p["free"] else None,
            "teams": [[text_or_empty(t.value[T_TAG]), text_or_empty(t.value[T_NAME])]
                      for t in sorted(save.doc.section(TEAMS).value, key=lambda x: text_or_empty(x.value[T_NAME]).lower())]
                      if not p["me"] else []}


# ---------------------------------------------------------------- what changed since a backup
DIFF_SECTIONS = {TEAMS: "Teams", GLOBALS: "Career settings", TRAINING: "Training plan", FINANCE: "Club money",
                 SPONSORS: "Sponsors", TOURNAMENTS: "Tournaments", SHOP: "Shop", OWNED: "Gear you own",
                 EQUIPPED: "Equipped gear"}
DIFF_PEOPLE_MAX = 60  # people listed with every change; the rest are only counted


def shown_value(info):
    value = info["value"]
    if info.get("options"):
        value = next((label for v, label in info["options"] if v == value), value)
    if info["kind"] == "percent":
        return f"{value} %"
    return "–" if value in ("", None) else value


def person_values(save, p):
    """{label: value} for a person's fields and stats, as the editor shows them."""
    doc, values = save.doc, {}
    for key, (path, label, kind) in person_paths(save, p).items():
        values[label] = shown_value(field_info(save, key, doc.node(path), label, kind))
    _, stats = stat_map(save, p)
    for key, stat in stats.items():
        values[NAMES[key] if key < len(NAMES) else f"Stat {key}"] = round(stat[1].value[0].value[-1].value, 1)
    values["Team"] = save.team_name_of(p["team"]) if p["team"] else "free agent"
    return values


def changed(old, new):
    return [{"what": k, "old": old.get(k, "–"), "new": new.get(k, "–")}
            for k in list(old) + [k for k in new if k not in old] if old.get(k, "–") != new.get(k, "–")]


def diff_saves(old, new):
    """Changes from save `old` (a backup) to save `new`: your club, people, and other parts of the game."""
    def raw(save, s, i):
        offs = save.doc.records[s]
        return save.doc.data[offs[i]:offs[i + 1]]

    def club(save):
        team, finance = save.team(), save.doc.section(FINANCE).value
        values = {label: shown_value(field_info(save, key, team[index], label, kind))
                  for key, (index, label, kind) in CLUB_FIELDS.items()
                  if index < len(team) and team[index].kind == ("int" if kind in ("int100", "int10k") else "str")}
        values.update({f"{label} budget ($)": round(finance[i].value) for _, (i, label) in BUDGETS.items()})
        values["Club funds ($)"] = round(sum(finance[i].value for _, (i, _) in BUDGETS.items()))
        return values

    old_ids = {p["id"] or p["ref"]: p for p in old.people}
    new_ids = {p["id"] or p["ref"]: p for p in new.people}
    candidates = []
    for key, p in new_ids.items():
        q = old_ids.get(key)
        if q is None or raw(old, q["s"], q["i"]) != raw(new, p["s"], p["i"]):
            mine = p["team"] == new.tag or (q is not None and q["team"] == old.tag)
            candidates.append((not mine, p["nick"].lower(), q, p))
    candidates.sort(key=lambda c: c[:2])
    people, hidden = [], 0
    for _, _, q, p in candidates:
        if len(people) >= DIFF_PEOPLE_MAX:
            hidden += 1
            continue
        rows = changed(person_values(old, q), person_values(new, p)) if q else [{"what": "New person", "old": "–", "new": p["nick"]}]
        if rows:
            people.append({"nick": p["nick"], "ref": p["ref"], "mine": p["team"] == new.tag, "changes": rows})
    gone = [p["nick"] for k, p in old_ids.items() if k not in new_ids]

    other, unnamed = [], 0
    for s in range(min(len(old.doc.top), len(new.doc.top)) - 1):
        if s in (SQUAD, STAFF):
            continue
        if old.doc.data[old.doc.top[s]:old.doc.top[s + 1]] != new.doc.data[new.doc.top[s]:new.doc.top[s + 1]]:
            if s in DIFF_SECTIONS:
                other.append(DIFF_SECTIONS[s])
            else:
                unnamed += 1
    return {"gameDate": [old.game_date, new.game_date], "club": changed(club(old), club(new)),
            "people": people, "morePeople": hidden, "gone": gone[:DIFF_PEOPLE_MAX], "other": sorted(other),
            "otherUnnamed": unnamed}


# ---------------------------------------------------------------- ændringer
def check_number(value, lo, hi, what):
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise UserError(f"{what} must be a number.")
    if not lo <= v <= hi:
        raise UserError(f"{what} must be between {lo:,} and {hi:,}.")
    return v


def encode_field(kind, node, value, label, save=None, limit=60):
    if kind == "longtext":
        kind, limit = "text", 2000
    if kind == "text":
        text = str(value).strip()
        if len(text.encode("utf-8")) > limit:
            raise UserError(f"{label} is too long.")
        return Raw(pack(text if text or node.kind == "str" else None))
    if kind == "country":
        if value != node.value and value not in save.countries:
            raise UserError("Select a country from the list.")
        return Raw(pack(str(value)))
    if kind == "vetomap":
        val = str(value)
        if val != node.value and val not in VETO_MAP_KEYS:
            raise UserError("Select a map from the list.")
        return Raw(pack(val))
    if kind == "color":
        color = str(value).upper()
        if not re.fullmatch(r"#[0-9A-F]{6}", color):
            raise UserError(f"{label}: invalid color.")
        return Raw(pack(color))
    if kind == "number":
        return Raw(pack(int(check_number(value, 0, 2_000_000_000, label))))
    if kind == "int100":
        return Raw(pack(int(check_number(value, 0, 100, label))))
    if kind == "int10k":
        return Raw(pack(int(check_number(value, 0, 10_000, label))))
    if kind == "money":
        return Raw(pack(float(check_number(value, 0, 10_000_000, label))))
    if kind == "date":
        try:
            return pack_date(value)
        except ValueError:
            raise UserError(f"{label}: invalid date.")
    raise UserError("This field cannot be edited.")


def rename_edits(save, p, new):
    """Change nickname everywhere in the save file where the player is referenced by it."""
    old = save.doc.record(p["s"], p["i"]).value[P_NICK].value
    new = str(new).strip()
    if not new or len(new.encode("utf-8")) > 30:
        raise UserError("Nickname must be 1-30 characters.")
    if new == old:
        return {}
    if old in save.team_words or new in save.team_words:
        raise UserError("That nickname matches a team name, so it cannot be renamed safely.")
    if any(o is not p and old in (o["id"], o["nick"]) for o in save.people):
        raise UserError("Another person has the same name, so it cannot be renamed safely.")
    if save.doc.find_strings(new):
        raise UserError(f"The name '{new}' is already in use in this save file.")
    edits = {}
    for path in save.doc.find_strings(old):
        if path[0] in (SQUAD, STAFF) and path[:2] != (p["s"], p["i"]):
            continue  # en anden person, der tilfældigvis har samme tekst
        if path[:2] == (p["s"], p["i"]) and path[2] in (P_FIRST, P_LAST, FIELDS["country"][0]):
            continue  # personens eget for-/efternavn eller land, der tilfældigvis er det samme ord
        edits[path] = Raw(pack(new))
    return edits


def stat_edits(save, p, stats, added):
    """Rettelser af stats. Tilføjede stats kræver, at hele kortet skrives på ny."""
    path, current = stat_map(save, p)
    if path is None:
        raise UserError("This person has no stats in the save file.")
    clean = {}
    for key, value in {**stats, **added}.items():
        k = int(key)
        if not 0 <= k < len(NAMES):
            raise UserError("Unknown stat.")
        if str(key) in stats and k not in current:
            raise UserError("This person does not have that stat.")
        if k not in current and k not in ROLE_STATS.get(role_key(save, p), []):
            who = "players" if not p["staff"] else STAFF_ROLES.get(role_key(save, p), "this role") + "s"
            raise UserError(f"{NAMES[k]} cannot be added: {who} do not have that stat in the game.")
        clean[k] = check_number(value, 0, 20, NAMES[k])
    new_keys = [k for k in clean if k not in current]
    data = save.doc.data
    if not new_keys:  # kun den aktuelle værdi (sidste tal i historikken) skiftes
        order = list(current)
        edits = {}
        for k, v in clean.items():
            last = len(current[k][1].value[0].value) - 1
            edits[(*path, order.index(k) * 2 + 1, 0, last)] = Raw(pack(v))
        return edits
    template = next(iter(current.values()))[1].value[0].value if current else []
    entries = {}
    for k, (key_node, value_node) in current.items():
        if k in clean:
            values = value_node.value[0].value
            entries[Raw(raw_of(data, key_node))] = [[raw_of(data, x) for x in values[:-1]] + [clean[k]]]
        else:
            entries[Raw(raw_of(data, key_node))] = Raw(raw_of(data, value_node))
    for k in new_keys:  # samme form som de andre stats: historik, hvor tomme pladser er 0
        history = [0.0 if t.value == 0.0 else clean[k] for t in template[:-1]] + [clean[k]] if template else [clean[k]]
        entries[k] = [history]
    return {path: Raw(pack(entries))}


def contract_ok(save, p):
    c = save.doc.record(p["s"], p["i"]).value[P_CONTRACT]
    return c.kind == "array" and len(c.value) > 7 and c.value[7].kind == "array" and c.value[7].value \
        and c.value[7].value[0].kind == "array" and c.value[7].value[0].value


def sign_problem(save, p):
    """Why the person cannot be signed to your team, or None."""
    if p["team"] == save.tag:
        return "This person is already on your team."
    if not p["free"] and p["team"] not in save.team_by_tag:
        return "Could not find this person's current team in the save file."
    if not contract_ok(save, p):
        return "This person's contract has an unexpected format, so they cannot be signed."
    if p["staff"]:
        role = save.doc.record(p["s"], p["i"]).value[P_ROLE].value
        for sid in [x.value for x in save.team()[T_STAFF].value]:
            other = save.by_id.get(sid)
            if other and other["role"] == STAFF_ROLES.get(role):
                rname = STAFF_ROLES.get(role, "staff member in that role")
                art = "an" if rname[:1].lower() in "aeiou" else "a"
                return f"You already have {art} {rname}. Release them first."
    return None


def leave_team_edits(save, team_index, p, name):
    """Tag personen ud af et holds trup, startopstilling eller staff. Opstillingen fyldes op fra bænken."""
    data, team = save.doc.data, save.team(team_index)
    if p["staff"]:
        kept = [x for x in team[T_STAFF].value if x.value != p["id"]]
        return {save.team_path(T_STAFF, team_index): Raw(pack([raw_of(data, x) for x in kept]))}
    squad = [x for x in team[T_SQUAD].value if x.value != name]
    lineup = [x for x in team[T_LINEUP].value if x.value != name]
    in_lineup = {x.value for x in lineup}
    for x in squad:  # første bænkspiller rykker op, hvis der mangler en i startopstillingen
        if len(lineup) >= 5:
            break
        if x.value not in in_lineup:
            lineup.append(x)
            in_lineup.add(x.value)
    return {save.team_path(T_SQUAD, team_index): Raw(pack([raw_of(data, x) for x in squad])),
            save.team_path(T_LINEUP, team_index): Raw(pack([raw_of(data, x) for x in lineup]))}


# ---------------------------------------------------------------- træningsplanen (sektion 23)
# Én post pr. træner og spiller: [træner-id, spillerens kaldenavn, [attributter i fokus]], samlet træner for træner.
def training_entries(save):
    """[[træner, spiller, fokus, rå bytes]], eller None hvis planen ser anderledes ud end ventet."""
    t = save.doc.section(TRAINING)
    if t.kind != "array":
        return None
    out = []
    for e in t.value:
        v = e.value if e.kind == "array" else None
        if not v or len(v) != 3 or v[0].kind != "str" or v[1].kind != "str" or v[2].kind != "array" \
                or any(x.kind != "int" for x in v[2].value):
            return None
        out.append([v[0].value, v[1].value, [x.value for x in v[2].value], raw_of(save.doc.data, e)])
    return out


def trainer_flag(save, trainer_id):
    p = save.by_id.get(trainer_id)
    return ROLE_FLAG.get(p["role"]) if p else None


def training_edit(entries):
    """Hele planen skrevet igen. Uændrede poster genbruges byte for byte."""
    return {(TRAINING,): Raw(pack([e[3] if e[3] is not None else [e[0], e[1], e[2]] for e in entries]))}


def default_focus(flag, player_role):
    if flag == 1:
        return TRAINING_DEFAULT.get(player_role, [2, 5, 6])
    return list(TRAINERS[flag][2]) if flag in TRAINERS else None


def add_player_training(save, entries, name, player_role):
    """Giv en ny spiller en plan hos hver træner, lagt sidst i trænerens gruppe."""
    out = []
    for k, e in enumerate(entries):
        out.append(e)
        last_of_group = k + 1 == len(entries) or entries[k + 1][0] != e[0]
        if last_of_group and not any(x[0] == e[0] and x[1] == name for x in entries):
            focus = default_focus(trainer_flag(save, e[0]), player_role) or list(e[2])
            out.append([e[0], name, focus, None])
    return out


def add_trainer_training(save, entries, trainer_id, flag):
    """En ny træner får en plan for hver spiller på holdet."""
    if flag not in TRAINERS or any(e[0] == trainer_id for e in entries):
        return entries
    out = list(entries)
    for nick in [x.value for x in save.team()[T_SQUAD].value]:
        player = next((p for p in save.people if not p["staff"] and p["id"] == nick), None)
        role = save.doc.record(player["s"], player["i"]).value[P_ROLE].value if player else 2
        out.append([trainer_id, nick, default_focus(flag, role), None])
    return out


def player_training(save, p):
    """Spillerens plan hos hver træner på holdet, som siden viser den."""
    entries = training_entries(save)
    if entries is None or p["staff"] or p["team"] != save.tag:
        return []
    trainers = []
    for e in entries:
        if e[0] not in trainers:
            trainers.append(e[0])
    shown = []
    for tid in trainers:
        flag = trainer_flag(save, tid)
        if flag not in TRAINERS:
            continue
        options, count, _ = TRAINERS[flag]
        mine = next((e for e in entries if e[0] == tid and e[1] == p["id"]), None)
        shown.append({"trainer": tid, "name": save.by_id[tid]["nick"], "role": STAFF_ROLES[flag],
                      "picks": mine[2] if mine else [], "count": len(mine[2]) if mine else count,
                      "options": [[k, NAMES[k]] for k in options]})
    return shown


def training_change(save, p, wanted):
    """Update a player's training focus. wanted: {trainer_id: [stat_ids]}."""
    entries = training_entries(save)
    if entries is None:
        raise UserError("The training plan has an unexpected format and cannot be edited.")
    allowed = {t["trainer"]: t for t in player_training(save, p)}
    for tid, picks in wanted.items():
        t = allowed.get(tid)
        if not t:
            raise UserError("Unknown trainer.")
        picks = [int(x) for x in picks]
        if len(picks) != t["count"] or len(set(picks)) != len(picks) \
                or any(k not in [o[0] for o in t["options"]] for k in picks):
            what = "1 attribute" if t["count"] == 1 else f"{t['count']} different attributes"
            raise UserError(f"Select {what} for {t['name']}.")
        mine = next((e for e in entries if e[0] == tid and e[1] == p["id"]), None)
        if mine:
            mine[2], mine[3] = picks, None
        else:  # player had no plan with this trainer yet
            entries = add_player_training(save, entries, p["id"], None)
            next(e for e in entries if e[0] == tid and e[1] == p["id"])[2] = picks
    return training_edit(entries)


def release_problem(save, p, allow_any=False):
    if p["free"]:
        return "This person is already a free agent."
    if not allow_any and p["team"] != save.tag:
        return "This person is not on your team."
    if p["team"] not in save.team_by_tag:
        return "Could not find this person's team in the save file."
    if p["me"]:
        return "You cannot release yourself."
    if not contract_ok(save, p):
        return "This person's contract has an unexpected format."
    return None


def release_edits(save, p, allow_any=False):
    """Gør personen fri, som en fri agent i spillet ser ud: intet hold, ingen kontraktdatoer."""
    problem = release_problem(save, p, allow_any=allow_any)
    if problem:
        raise UserError(problem)
    base, data = (p["s"], p["i"]), save.doc.data
    f = save.doc.record(*base).value
    edits = {base + (P_TEAM,): Raw(pack("")), base + (P_CONTRACT, 0): Raw(pack(False))}
    for index in (1, 2, 3):
        edits[base + (P_CONTRACT, index)] = Raw(b"\xc7\x0c\xff" + EMPTY_DATE)  # ext8, 12 bytes, type -1
    name = f[P_NICK].value
    team_idx = save.team_by_tag[p["team"]]
    edits.update(leave_team_edits(save, team_idx, p, name))
    if team_idx == save.team_idx:
        entries = training_entries(save)
        if entries is not None:  # spillerens planer, eller trænerens planer for alle spillere, forsvinder
            kept = [e for e in entries if (e[0] != p["id"] if p["staff"] else e[1] != name)]
            if len(kept) != len(entries):
                edits.update(training_edit(kept))
    return edits


def move_edits(save, p, target_tag, end, wage):
    """Move any player or staff member to any team."""
    if p["me"]:
        raise UserError("You cannot move yourself.")
    if target_tag == save.tag:
        return sign_edits(save, p, end, wage)
    target_idx = save.team_by_tag.get(target_tag)
    if target_idx is None:
        raise UserError("Unknown target team.")
    if p["team"] == target_tag:
        raise UserError("This person is already on that team.")
    if not p["free"] and p["team"] not in save.team_by_tag:
        raise UserError("Could not find this person's current team in the save file.")
    if not contract_ok(save, p):
        raise UserError("This person's contract has an unexpected format.")
    if end <= save.game_date:
        raise UserError("Contract end date must be after the current game date.")
    doc, data, base = save.doc, save.doc.data, (p["s"], p["i"])
    f = doc.record(*base).value
    target_team = save.team(target_idx)
    if p["staff"]:
        role = STAFF_ROLES.get(f[P_ROLE].value)
        for sid in [x.value for x in target_team[T_STAFF].value]:
            other = save.by_id.get(sid)
            if other and other["role"] == role:
                art = "an" if (role or "")[:1].lower() in "aeiou" else "a"
                raise UserError(f"{save.team_name_of(target_tag)} already has {art} {role}. Release them first.")
    edits = {base + (P_TEAM,): Raw(pack(target_tag)), base + (P_CONTRACT, 0): Raw(pack(True))}
    for index, value in ((1, save.game_date), (2, end), (3, save.game_date)):
        edits[base + (P_CONTRACT, index)] = pack_date(value)
    history = f[P_CONTRACT].value[7].value[0].value
    edits[base + (P_CONTRACT, 7, 0, len(history) - 1)] = Raw(pack(float(check_number(wage, 0, 10_000_000, "Wage"))))
    name = f[P_NICK].value
    if not p["free"]:
        old_idx = save.team_by_tag[p["team"]]
        edits.update(leave_team_edits(save, old_idx, p, name))
        if old_idx == save.team_idx:
            entries = training_entries(save)
            if entries is not None:
                kept = [e for e in entries if (e[0] != p["id"] if p["staff"] else e[1] != name)]
                if len(kept) != len(entries):
                    edits.update(training_edit(kept))
    if p["staff"]:
        edits[save.team_path(T_STAFF, target_idx)] = Raw(pack([raw_of(data, x) for x in target_team[T_STAFF].value] + [p["id"]]))
    else:
        edits[save.team_path(T_SQUAD, target_idx)] = Raw(pack([raw_of(data, x) for x in target_team[T_SQUAD].value] + [name]))
        if len(target_team[T_LINEUP].value) < 5:
            edits[save.team_path(T_LINEUP, target_idx)] = Raw(pack([raw_of(data, x) for x in target_team[T_LINEUP].value] + [name]))
    return edits


def sign_edits(save, p, end, wage, nick=None, role=None):
    """Hent en spiller eller staff til dit hold, også fra andre hold. nick: spillerens nye kaldenavn."""
    problem = sign_problem(save, p)
    if problem:
        raise UserError(problem)
    doc, data, base = save.doc, save.doc.data, (p["s"], p["i"])
    f = doc.record(*base).value
    if end <= save.game_date:
        raise UserError("Contract end date must be after the current game date.")
    edits = {base + (P_TEAM,): Raw(pack(save.tag))}
    c = f[P_CONTRACT].value
    edits[base + (P_CONTRACT, 0)] = Raw(pack(True))
    for index, value in ((1, save.game_date), (2, end), (3, save.game_date)):
        edits[base + (P_CONTRACT, index)] = pack_date(value)
    history = c[7].value[0].value
    edits[base + (P_CONTRACT, 7, 0, len(history) - 1)] = Raw(pack(float(check_number(wage, 0, 10_000_000, "Wage"))))
    if not p["free"]:  # fra et andet hold: tag personen ud dér
        edits.update(leave_team_edits(save, save.team_by_tag[p["team"]], p, f[P_NICK].value))
    team = save.team()
    if p["staff"]:  # nogle staff har kaldenavnet som id; får de nyt navn, får de også nyt id
        staff_id = nick if nick and f[P_ID].value == f[P_NICK].value else p["id"]
        edits[save.team_path(T_STAFF)] = Raw(pack([raw_of(data, x) for x in team[T_STAFF].value] + [staff_id]))
        entries = training_entries(save)
        if entries is not None:  # en ny coach, psykolog eller fysio får en plan for hver spiller
            new = add_trainer_training(save, entries, staff_id, f[P_ROLE].value)
            if new is not entries:
                edits.update(training_edit(new))
        return edits
    name = nick or f[P_NICK].value
    edits[save.team_path(T_SQUAD)] = Raw(pack([raw_of(data, x) for x in team[T_SQUAD].value] + [name]))
    if len(team[T_LINEUP].value) < 5:
        edits[save.team_path(T_LINEUP)] = Raw(pack([raw_of(data, x) for x in team[T_LINEUP].value] + [name]))
    entries = training_entries(save)
    if entries:
        edits.update(training_edit(add_player_training(save, entries, name, role if role is not None else f[P_ROLE].value)))
    return edits


def default_end(save):
    d = datetime.date.fromisoformat(save.game_date)
    return d.replace(year=d.year + 2).isoformat()


def pick_blank_player(save):
    """En ukendt fri spiller uden rigtigt navn, som kan blive til en ny spiller."""
    candidates = [p for p in save.people if not p["staff"] and p["free"] and not p["full"]]
    candidates.sort(key=lambda p: p["rating"])
    for p in candidates:
        f = save.doc.record(p["s"], p["i"]).value
        if len(f) > 43 and f[43].kind == "bool" and not f[43].value and len(f[P_CONTRACT].value) > 7:
            return p
    raise UserError("No available blank free-agent player found.")


# ---------------------------------------------------------------- API
def api_people(save, q, scope):
    q = q.strip().lower()
    if scope == "free":
        rows = [p for p in save.people if p["free"] and not p["staff"]]
    elif scope == "freestaff":
        rows = [p for p in save.people if p["free"] and p["staff"]]
    elif scope == "all" or q:
        rows = save.people
    else:
        rows = [p for p in save.people if p["team"] == save.tag]
    if q:
        rows = [p for p in rows if q in (p["nick"] + " " + p["full"]).lower()]
    if scope in ("free", "freestaff") and not q:
        rows = sorted(rows, key=lambda p: -p["rating"])
    else:
        rows = sorted(rows, key=lambda p: (p["nick"].lower() != q, p["staff"], not p["me"], p["nick"].lower()))
    keys = ("ref", "id", "nick", "full", "country", "team", "staff", "free", "me", "role")
    starters = {x.value for x in save.team()[T_LINEUP].value if x.kind == "str"}
    return [{**{k: p[k] for k in keys}, **person_summary(save, p),
             "starter": p["team"] == save.tag and not p["staff"] and p["id"] in starters} for p in rows[:80]]


def person_summary(save, p):
    """Role and average stat (0-20) for the squad list."""
    out = {"overall": 0}
    try:
        f = save.doc.record(p["s"], p["i"]).value
        if not p["staff"] and f[P_ROLE].kind == "int":
            out["role"] = CHOICES["role"][2].get(f[P_ROLE].value, "")
        _, stats = stat_map(save, p)
        values = [v.value[0].value[-1].value for _, v in stats.values()]
        if values:
            out["overall"] = round(sum(values) / len(values), 1)
    except Exception:
        pass
    return out


def api_save(store, save, body):
    edits = {}
    if body.get("ref"):
        p = save.person(body["ref"])
        allowed = person_paths(save, p)
        for key, value in (body.get("fields") or {}).items():
            if key not in allowed:
                raise UserError("That field does not exist on this person.")
            path, label, kind = allowed[key]
            if kind == "nick":
                edits.update(rename_edits(save, p, value))
            elif kind == "select":
                options = CHOICES[key][2]
                if int(value) not in options:
                    raise UserError("Invalid selection.")
                node = save.doc.node(path)
                edits[path] = Raw(pack(bool(int(value)) if node.kind == "bool" else int(value)))
                if key == "status" and int(value) == 4:
                    edits.update(clear_injury_edits(save, p))
            elif kind == "percent":
                edits.update(potential_edits(save, p, value))
            else:
                edits[path] = encode_field(kind, save.doc.node(path), value, label, save)
        if body.get("stats") or body.get("addStats"):
            edits.update(stat_edits(save, p, body.get("stats") or {}, body.get("addStats") or {}))
        if body.get("training"):
            edits.update(training_change(save, p, body["training"]))
    edits.update(income_edits(save, body))
    edits.update(gear_edits(save, body))
    edits.update(map_edits(save, body))
    edits.update(transfer_edits(save, body))
    edits.update(ers_edits(save, body))
    edits.update(career_edits(save, body))
    edits.update(team_training_edits(save, body))
    edits.update(any_team_edits(save, body))
    for ref, value in (body.get("wages") or {}).items():
        p = save.person(ref)
        path = person_paths(save, p).get("wage")
        if p["team"] != save.tag or not path:
            raise UserError("Wage cannot be edited for this person.")
        edits[path[0]] = encode_field("money", None, value, f"Wage for {p['nick']}")
    if body.get("club"):
        team = save.team()
        for key, value in body["club"].items():
            if key == "ers":
                edits.update(ers_edits(save, {"ers": value}))
                continue
            if key not in CLUB_FIELDS:
                raise UserError("Unknown club field.")
            index, label, kind = CLUB_FIELDS[key]
            expected = "int" if kind in ("int100", "int10k") else "str"
            if team[index].kind != expected:
                raise UserError(f"{label} has an unexpected format and cannot be edited.")
            edits[save.team_path(index)] = encode_field(kind, team[index], value, label, save, limit=200)
    if body.get("budgets"):
        section = save.doc.section(FINANCE)
        if section.kind != "array" or len(section.value) != 6 or any(n.kind != "int" for n in section.value[:5]):
            raise UserError("Finances have an unexpected format and cannot be edited.")
        for key, value in body["budgets"].items():
            if key not in BUDGETS:
                raise UserError("Unknown budget.")
            edits[(FINANCE, BUDGETS[key][0])] = Raw(pack(int(check_number(value, 0, 2_000_000_000, BUDGETS[key][1]))))
    return {"backup": store.write(save, body.get("stamp"), edits)}


def api_sign(store, save, body):
    p = save.person(body.get("ref", ""))
    edits = sign_edits(save, p, str(body.get("end") or default_end(save)), body.get("wage", 3000))
    return {"backup": store.write(save, body.get("stamp"), edits), "ref": p["ref"]}


def api_release(store, save, body):
    p = save.person(body.get("ref", ""))
    edits = release_edits(save, p, allow_any=bool(body.get("anyTeam")))
    return {"backup": store.write(save, body.get("stamp"), edits), "ref": p["ref"]}


def api_move(store, save, body):
    p = save.person(body.get("ref", ""))
    edits = move_edits(save, p, str(body.get("team", "")), str(body.get("end") or default_end(save)), body.get("wage", 3000))
    return {"backup": store.write(save, body.get("stamp"), edits), "ref": p["ref"]}


def api_restore(store, save, body):
    return {"backup": store.restore(save.slot_id, str(body.get("file", "")))}


def active_map_pool(save):
    """Spillets aktive 7-korts map pool (sektion 22[4]) eller None hvis uventet form."""
    if GLOBALS >= len(save.doc.top) - 1:
        return None
    g = save.doc.section(GLOBALS)
    if g.kind != "array" or len(g.value) < 5 or g.value[4].kind != "array":
        return None
    vals = g.value[4].value
    if any(x.kind != "int" or not 0 <= x.value < len(MAP_NAMES) for x in vals):
        return None
    return [x.value for x in vals]


def api_map_pool(store, save, body):
    cur = active_map_pool(save)
    if cur is None:
        raise UserError("Active map pool was not found in this save file.")
    raw = body.get("maps")
    if not isinstance(raw, list):
        raise UserError("Invalid map pool.")
    try:
        chosen = sorted({int(x) for x in raw})
    except (TypeError, ValueError):
        raise UserError("Invalid map pool.")
    if len(chosen) != 7 or any(not 0 <= k < len(MAP_NAMES) for k in chosen):
        raise UserError("Select exactly 7 maps for the active map pool.")
    return {"backup": store.write(save, body.get("stamp"), {(GLOBALS, 4): Raw(pack(chosen))})}


def finance_postings(save):
    """De seneste 25 regnskabsposteringer (sektion 25[5]) i læsbar form."""
    sec = save.doc.section(FINANCE)
    if sec.kind != "array" or len(sec.value) < 6 or sec.value[5].kind != "array":
        return []
    out = []
    for node in reversed(sec.value[5].value[-25:]):
        v = node.value if node.kind == "array" else []
        if len(v) < 6:
            continue
        ft = v[3].value if v[3].kind == "int" else -1
        amt = v[5].value if v[5].kind in ("int", "float") else 0
        raw_text = v[1].value if v[1].kind == "str" else ""
        clean = re.sub(r"<[^>]+>", "", raw_text).strip()
        out.append({"date": read_date(v[2]) or "", "type": FINANCE_TYPES[ft] if 0 <= ft < len(FINANCE_TYPES) else "",
                    "text": clean, "amount": round(amt)})
    return out


def api_club(save):
    finance = save.doc.section(FINANCE).value
    team = save.team()
    club = [field_info(save, key, team[index], label, kind)
            for key, (index, label, kind) in CLUB_FIELDS.items()
            if team[index].kind == ("int" if kind in ("int100", "int10k") else "str")]
    wages = []
    for p in sorted((p for p in save.people if p["team"] == save.tag), key=lambda p: (p["staff"], p["nick"].lower())):
        path = person_paths(save, p).get("wage")
        if path:
            wages.append({"ref": p["ref"], "nick": p["nick"], "role": p["role"] if p["staff"] else "Player",
                          "value": round(save.doc.node(path[0]).value)})
    ers_val, _, _ = team_ers(save)
    rank = team[T_PREV_RANK].value if T_PREV_RANK < len(team) and team[T_PREV_RANK].kind == "int" else None
    acad_idx = academy_index_of(save)
    my_academy = api_team_detail(save, text_or_empty(save.team(acad_idx)[T_TAG])) if acad_idx is not None else None
    return {"team": save.team_name, "tag": save.tag, "country": text_or_empty(team[3]),
            "logoKey": text_or_empty(team[19]) if len(team) > 19 else "",
            "club": club, "wages": wages, "maps": map_training(save)[1],
            "mapPool": active_map_pool(save), "postings": finance_postings(save),
            "ers": ers_val, "rank": rank, "lineup": team_lineup(save), "career": career_settings(save),
            "academy": my_academy, "academies": academy_summary_list(save),
            "budgets": [{"key": k, "label": label, "value": finance[i].value} for k, (i, label) in BUDGETS.items()]}


def api_create(store, save, body):
    nick = str(body.get("nick", "")).strip()
    p = pick_blank_player(save)
    edits = rename_edits(save, p, nick)
    base = (p["s"], p["i"])
    for key in ("first", "last"):
        edits[base + (FIELDS[key][0],)] = encode_field("text", save.doc.node(base + (FIELDS[key][0],)),
                                                       body.get(key, ""), FIELDS[key][1])
    for key in ("role", "role2"):
        value = int(body.get(key, 0))
        if value not in CHOICES[key][2]:
            raise UserError("Invalid role.")
        edits[base + CHOICES[key][0]] = Raw(pack(value))
    signing = sign_edits(save, p, str(body.get("end") or default_end(save)), body.get("wage", 3000), nick,
                         int(body.get("role", 0)))
    edits.update(signing)
    edits.update(creation_stats(save, p, body))
    if body.get("potential") not in (None, ""):
        edits.update(potential_edits(save, p, body["potential"]))
    if body.get("birth"):
        edits[base + (FIELDS["birth"][0],)] = encode_field("date", None, body["birth"], "Birth Date")
    return {"backup": store.write(save, body.get("stamp"), edits), "ref": p["ref"]}


def taken_roles(save):
    return sorted({save.by_id[x.value]["role"] for x in save.team()[T_STAFF].value if x.value in save.by_id})


def api_create_staff(store, save, body):
    """Create new staff: takes a free agent in the chosen role, applies your details and signs them to your team."""
    try:
        role = int(body.get("role", 0))
    except (TypeError, ValueError):
        role = 0
    if role not in STAFF_ROLES or role == 512:
        raise UserError("Select a role.")
    if STAFF_ROLES[role] in taken_roles(save):
        art = "an" if STAFF_ROLES[role][:1].lower() in "aeiou" else "a"
        raise UserError(f"You already have {art} {STAFF_ROLES[role]}. Release them first.")
    first, last = str(body.get("first", "")).strip(), str(body.get("last", "")).strip()
    nick = str(body.get("nick", "")).strip() or f"{first} {last}".strip()
    if not nick:
        raise UserError("Enter a name.")
    candidates = [p for p in save.people if p["staff"] and p["free"] and p["role"] == STAFF_ROLES[role]
                  and contract_ok(save, p)]
    if not candidates:
        raise UserError("No available free-agent staff found for that role.")
    p = min(candidates, key=lambda p: p["rating"])
    base = (p["s"], p["i"])
    # Staff generated by the game have no nickname and are displayed by first and last name.
    edits = rename_edits(save, p, nick) if save.doc.node(base + (P_NICK,)).kind == "str" else {}
    for key, value in (("first", first), ("last", last)):
        path = base + (FIELDS[key][0],)
        edits[path] = encode_field("text", save.doc.node(path), value, FIELDS[key][1])
    if body.get("birth"):
        edits[base + (FIELDS["birth"][0],)] = encode_field("date", None, body["birth"], "Birth Date")
    edits.update(sign_edits(save, p, str(body.get("end") or default_end(save)), body.get("wage", 3000), nick))
    edits.update(creation_stats(save, p, body))
    return {"backup": store.write(save, body.get("stamp"), edits), "ref": p["ref"]}


def api_team(store, save, body):
    """Bulk-edit your team: stats, mood, status, reputation title, wage, potential, contract end and flags."""
    scope = body.get("scope", "players")
    people = [p for p in save.people if p["team"] == save.tag
              and (scope == "all" or p["staff"] == (scope == "staff"))]
    value = body.get("stats")
    value = None if value in (None, "") else check_number(value, 1, 20, "Stats")
    wage = body.get("wage")
    wage = None if wage in (None, "") else float(check_number(wage, 0, 10_000_000, "Wage"))
    potential = body.get("potential")
    potential = None if potential in (None, "") else check_number(potential, 10, 100, "Potential / Ceiling (%)")
    clear_flags = bool(body.get("clearFlags"))
    choices = {}
    for key in ("mood", "status", "title"):
        if body.get(key) not in (None, ""):
            if int(body[key]) not in CHOICES[key][2]:
                raise UserError("Invalid selection.")
            choices[key] = int(body[key])
    end = str(body.get("end") or "")
    if value is None and wage is None and potential is None and not clear_flags and not choices and not end:
        raise UserError("Select at least one thing to change.")
    if end and end <= save.game_date:
        raise UserError("Contract end date must be after the current game date.")
    edits = {}
    touched = set()
    for p in people:
        before = len(edits)
        paths = person_paths(save, p)
        if value is not None:
            edits.update(fill_stats(save, p, value, body.get("addMissing")))
        for key, chosen in choices.items():
            path = paths.get(key)  # only if the person has this field (title: players only)
            if path and save.doc.node(path[0]).kind == "int":
                edits[path[0]] = Raw(pack(chosen))
                if key == "status" and chosen == 4:
                    edits.update(clear_injury_edits(save, p))
        if end and "end" in paths:  # your CEO has no end date
            edits[paths["end"][0]] = encode_field("date", None, end, "Contract End")
        if wage is not None and "wage" in paths:
            edits[paths["wage"][0]] = Raw(pack(wage))
        if potential is not None and not p["staff"] and "potential" in paths:
            edits.update(potential_edits(save, p, potential))
        if clear_flags and not p["staff"]:
            edits.update(clear_flags_edits(save, p, "all"))
        if len(edits) > before:
            touched.add(p["ref"])
    if not edits:
        raise UserError("There was nothing to change.")
    return {"backup": store.write(save, body.get("stamp"), edits), "count": len(touched)}


def fill_stats(save, p, value, add_missing=True):
    """Sæt alle personens stats til value, evt. også dem rollen bruger men mangler."""
    _, current = stat_map(save, p)
    if not current:
        return {}
    added = {str(k): value for k in ROLE_STATS.get(role_key(save, p), []) if k not in current} if add_missing else {}
    return stat_edits(save, p, {str(k): value for k in current}, added)


def creation_stats(save, p, body):
    value = body.get("stats")
    return {} if value in (None, "") else fill_stats(save, p, check_number(value, 1, 20, "Stats"))


# ---------------------------------------------------------------- sponsorer og turneringer
# Et sponsormål: [[måltype, [fremgang, mål, ...]], [belønningstype, [a, b]], opfyldt, udbetalt].
# Belønningstype 0 = penge (b er beløbet), 1 = udstyr (a = udstyrsplads, b = udstyrets id).
def sponsor_rewards(save):
    """(money_paths, item_paths, progress_paths, liste til siden) for dine sponsorers mål."""
    section = save.doc.section(SPONSORS)
    if section.kind != "array":
        return {}, {}, {}, []
    shop = gear_list(save, SHOP) or []
    item_names = {g["id"]: f"{g['name']} ({g['stars']:.1f}★)" for _, g, _ in shop}
    by_id = {x.value[0].value: i for i, x in enumerate(section.value) if x.kind == "array" and x.value}
    money, items, progress, shown = {}, {}, {}, []
    for sid in [x.value for x in save.team()[T_SPONSORS].value]:
        si = by_id.get(sid)
        if si is None:
            continue
        s = section.value[si].value
        goals = []
        if len(s) > 10 and s[10].kind == "array":
            for oi, goal in enumerate(s[10].value):
                g = goal.value if goal.kind == "array" else []
                if len(g) != 4 or g[1].kind != "array" or len(g[1].value) != 2:
                    continue
                kind, reward = g[1].value
                if reward.kind != "array" or len(reward.value) != 2:
                    continue
                info = {"key": f"{si}:{oi}", "done": g[2].value is True, "paid": g[3].value is True,
                        "current": None, "target": None}
                if g[0].kind == "array" and len(g[0].value) >= 2 and g[0].value[1].kind == "array":
                    qa = g[0].value[1].value
                    if len(qa) >= 2 and qa[0].kind == "int" and qa[1].kind == "int":
                        info["current"], info["target"] = qa[0].value, qa[1].value
                        progress[(si, oi)] = (SPONSORS, si, 10, oi, 0, 1, 0)
                if kind.value == 0 and reward.value[1].kind == "int":
                    info.update(reward="money", value=reward.value[1].value)
                    money[(si, oi)] = (reward.value[1].start, (SPONSORS, si, 10, oi, 1, 1, 1))
                elif kind.value == 1 and reward.value[0].kind == "int" and reward.value[1].kind == "str":
                    slot = reward.value[0].value
                    item_id = reward.value[1].value
                    info.update(reward="item", slot=slot, value=item_id, itemLabel=item_names.get(item_id, item_id))
                    items[(si, oi)] = (slot, (SPONSORS, si, 10, oi, 1, 1, 1))
                else:
                    continue
                goals.append(info)
        kind = s[6].value if s[6].kind == "int" else -1
        tier = s[5].value if len(s) > 5 and s[5].kind == "int" else 0
        tlabel = TIER_LABELS[tier] if 0 <= tier < len(TIER_LABELS) else str(tier)
        shown.append({"id": sid, "name": s[1].value, "tier": tier, "tierLabel": tlabel, "typeId": kind,
                      "type": SPONSOR_TYPES[kind] if 0 <= kind < len(SPONSOR_TYPES) else "",
                      "goals": goals})
    return money, items, progress, shown


def sponsor_catalog(save):
    """Alle tilgængelige sponsorer (status=0) sorteret med højeste tier og pengebelønning først."""
    section = save.doc.section(SPONSORS)
    if section.kind != "array":
        return []
    my_ids = {x.value for x in save.team()[T_SPONSORS].value if x.kind == "str"}
    my_types = set()
    for x in section.value:
        v = x.value if x.kind == "array" else []
        if len(v) > 7 and v[0].kind == "str" and v[0].value in my_ids and v[6].kind == "int":
            my_types.add(v[6].value)
    rows = []
    for x in section.value:
        v = x.value if x.kind == "array" else []
        if len(v) < 12 or v[0].kind != "str" or v[1].kind != "str" or v[7].kind != "int":
            continue
        sid = v[0].value
        if sid in my_ids or v[7].value != 0:
            continue
        tier = v[5].value if v[5].kind == "int" else 0
        kind = v[6].value if v[6].kind == "int" else -1
        money_total, items_count, goals_count = 0, 0, 0
        if v[10].kind == "array":
            for goal in v[10].value:
                g = goal.value if goal.kind == "array" else []
                if len(g) == 4 and g[1].kind == "array" and len(g[1].value) == 2 and g[1].value[1].kind == "array" and len(g[1].value[1].value) == 2:
                    goals_count += 1
                    rk, rv = g[1].value[0].value, g[1].value[1].value[1]
                    if rk == 0 and rv.kind == "int":
                        money_total += rv.value
                    elif rk == 1:
                        items_count += 1
        tlabel = TIER_LABELS[tier] if 0 <= tier < len(TIER_LABELS) else str(tier)
        rows.append({"id": sid, "name": v[1].value, "tier": tier, "tierLabel": tlabel, "typeId": kind,
                     "type": SPONSOR_TYPES[kind] if 0 <= kind < len(SPONSOR_TYPES) else "",
                     "typeTaken": kind in my_types, "goals": goals_count,
                     "moneyTotal": money_total, "itemsCount": items_count})
    rows.sort(key=lambda r: (-r["tier"], -r["moneyTotal"], r["name"].lower()))
    return rows


def api_sponsor_sign(store, save, body):
    """Sign an available sponsor for your team (at most one per sponsor type)."""
    sid = str(body.get("sponsorId", "")).strip()
    section = save.doc.section(SPONSORS)
    if section.kind != "array":
        raise UserError("Sponsors have an unexpected format.")
    my_ids = [x.value for x in save.team()[T_SPONSORS].value if x.kind == "str"]
    if sid in my_ids:
        raise UserError("Your team already has this sponsor.")
    si = next((i for i, x in enumerate(section.value) if x.kind == "array" and x.value and x.value[0].value == sid), None)
    if si is None:
        raise UserError("Unknown sponsor.")
    s = section.value[si].value
    if len(s) < 12 or s[7].kind != "int" or s[9].kind != "ext" or s[11].kind != "array":
        raise UserError("This sponsor has an unexpected format.")
    if s[7].value != 0:
        raise UserError("This sponsor is not available.")
    kind = s[6].value if s[6].kind == "int" else -1
    for x in section.value:
        v = x.value if x.kind == "array" else []
        if len(v) > 6 and v[0].kind == "str" and v[0].value in my_ids and v[6].kind == "int" and v[6].value == kind:
            tname = SPONSOR_TYPES[kind] if 0 <= kind < len(SPONSOR_TYPES) else "that type"
            art = "an" if tname[:1].lower() in "aeiou" else "a"
            raise UserError(f"You already have {art} {tname} sponsor ({v[1].value}). Drop it first.")
    data = save.doc.data
    teams_raw = [raw_of(data, x) for x in s[11].value]
    if not any(x.kind == "str" and x.value == save.tag for x in s[11].value):
        teams_raw.append(save.tag)
    my_raw = [raw_of(data, x) for x in save.team()[T_SPONSORS].value] + [sid]
    edits = {
        (SPONSORS, si, 7): Raw(pack(3)),
        (SPONSORS, si, 9): pack_date(save.game_date),
        (SPONSORS, si, 11): Raw(pack(teams_raw)),
        save.team_path(T_SPONSORS): Raw(pack(my_raw)),
    }
    return {"backup": store.write(save, body.get("stamp"), edits), "name": s[1].value}


def api_sponsor_drop(store, save, body):
    """Drop one of your team's current sponsors."""
    sid = str(body.get("sponsorId", "")).strip()
    section = save.doc.section(SPONSORS)
    my_nodes = save.team()[T_SPONSORS].value
    if not any(x.kind == "str" and x.value == sid for x in my_nodes):
        raise UserError("Your team does not have that sponsor.")
    si = next((i for i, x in enumerate(section.value) if x.kind == "array" and x.value and x.value[0].value == sid), None)
    if si is None:
        raise UserError("Unknown sponsor.")
    s = section.value[si].value
    data = save.doc.data
    teams_raw = [raw_of(data, x) for x in s[11].value if not (x.kind == "str" and x.value == save.tag)]
    my_raw = [raw_of(data, x) for x in my_nodes if not (x.kind == "str" and x.value == sid)]
    edits = {
        (SPONSORS, si, 7): Raw(pack(0)),
        (SPONSORS, si, 9): EMPTY_DATE_RAW,
        (SPONSORS, si, 11): Raw(pack(teams_raw)),
        save.team_path(T_SPONSORS): Raw(pack(my_raw)),
    }
    return {"backup": store.write(save, body.get("stamp"), edits), "name": s[1].value}


def api_sponsor_reset_goal(store, save, body):
    """Reset a sponsor objective (done/paid=False and progress=0) so it can be earned again."""
    key = str(body.get("key", ""))
    try:
        si, oi = (int(x) for x in key.split(":"))
    except ValueError:
        raise UserError("Unknown sponsor objective.")
    money, items, progress, _ = sponsor_rewards(save)
    if (si, oi) not in money and (si, oi) not in items:
        raise UserError("Unknown sponsor objective.")
    g = save.doc.section(SPONSORS).value[si].value[10].value[oi].value
    edits = {(SPONSORS, si, 10, oi, 2): Raw(pack(False)), (SPONSORS, si, 10, oi, 3): Raw(pack(False))}
    if (si, oi) in progress:
        edits[progress[(si, oi)]] = Raw(pack(0))
    return {"backup": store.write(save, body.get("stamp"), edits)}


def api_sponsor_complete_all(store, save, body):
    """Mark all unpaid objectives of one sponsor (or all active sponsors) as completed and set progress to target."""
    sid = str(body.get("sponsorId") or "").strip()
    _, _, progress, sponsors = sponsor_rewards(save)
    if sid:
        sponsors = [s for s in sponsors if s["id"] == sid]
        if not sponsors:
            raise UserError("Unknown sponsor.")
    edits = {}
    count = 0
    for s in sponsors:
        for g in s["goals"]:
            if g["paid"]:
                continue
            si, oi = (int(x) for x in g["key"].split(":"))
            needs_prog = (si, oi) in progress and g["target"] is not None and g["current"] != g["target"]
            if g["done"] and not needs_prog:
                continue
            edits[(SPONSORS, si, 10, oi, 2)] = Raw(pack(True))
            if (si, oi) in progress and g["target"] is not None:
                edits[progress[(si, oi)]] = Raw(pack(g["target"]))
            count += 1
    if not count:
        raise UserError("All objectives are already completed.")
    return {"backup": store.write(save, body.get("stamp"), edits), "count": count}


def api_sponsor_claim(store, save, body):
    """Claim one sponsor objective (key='si:oi'), one sponsor (sponsorId), or all unpaid sponsor objectives.
    Adds money rewards to unallocated club funds and item rewards to owned gear inventory."""
    key = str(body.get("key") or "").strip()
    sid = str(body.get("sponsorId") or "").strip()
    _, _, progress, sponsors = sponsor_rewards(save)
    targets = []
    if key:
        for s in sponsors:
            for g in s["goals"]:
                if g["key"] == key:
                    targets.append(g)
        if not targets:
            raise UserError("Unknown sponsor objective.")
    else:
        if sid:
            sponsors = [s for s in sponsors if s["id"] == sid]
            if not sponsors:
                raise UserError("Unknown sponsor.")
        for s in sponsors:
            for g in s["goals"]:
                if not g["paid"]:
                    targets.append(g)
    targets = [g for g in targets if not g["paid"]]
    if not targets:
        raise UserError("There are no unclaimed objectives to claim.")

    edits = {}
    money_added = 0
    wanted_items = []
    for g in targets:
        si, oi = (int(x) for x in g["key"].split(":"))
        edits[(SPONSORS, si, 10, oi, 2)] = Raw(pack(True))
        edits[(SPONSORS, si, 10, oi, 3)] = Raw(pack(True))
        if (si, oi) in progress and g["target"] is not None:
            edits[progress[(si, oi)]] = Raw(pack(g["target"]))
        if g["reward"] == "money":
            money_added += int(g["value"])
        elif g["reward"] == "item":
            wanted_items.append(g["value"])

    if money_added > 0:
        unalloc_idx = BUDGETS["unallocated"][0]
        cur_val = save.doc.section(FINANCE).value[unalloc_idx].value
        edits[(FINANCE, unalloc_idx)] = Raw(pack(min(2_000_000_000, cur_val + money_added)))

    items_added = 0
    if wanted_items:
        shop = gear_list(save, SHOP) or []
        owned = gear_list(save, OWNED)
        if shop and owned is not None:
            shop_by_id = {g["id"]: node for _, g, node in shop}
            data = save.doc.data
            have = [raw_of(data, node) for _, _, node in owned]
            have_ids = {g["id"] for _, g, _ in owned}
            for item_id in wanted_items:
                if item_id in shop_by_id and item_id not in have_ids:
                    have.append(raw_of(data, shop_by_id[item_id]))
                    have_ids.add(item_id)
                    items_added += 1
            if items_added:
                edits[(OWNED,)] = Raw(pack(have))

    return {"backup": store.write(save, body.get("stamp"), edits), "claimed": len(targets),
            "moneyAdded": money_added, "itemsAdded": items_added}


def tournaments(save):
    section = save.doc.section(TOURNAMENTS)
    if section.kind != "array":
        return []
    rows = []
    for i, t in enumerate(section.value):
        v = t.value if t.kind == "array" else []
        if len(v) > 10 and v[0].kind == "str" and v[TOUR_PRIZE].kind == "int":
            name = v[TOUR_NAME].value if v[TOUR_NAME].kind == "str" and v[TOUR_NAME].value else v[0].value
            country = v[TOUR_COUNTRY].value if v[TOUR_COUNTRY].kind == "str" else ""
            city = v[TOUR_CITY].value if v[TOUR_CITY].kind == "str" else ""
            tier = v[TOUR_TIER].value if v[TOUR_TIER].kind == "int" else 0
            is_lan = v[TOUR_LAN].kind == "bool" and v[TOUR_LAN].value is True
            ers_fund = v[TOUR_ERS].value if len(v) > TOUR_ERS and v[TOUR_ERS].kind == "int" else 0
            rows.append({
                "key": i, "id": v[0].value, "name": name,
                "place": ", ".join(x for x in (city, country) if x),
                "city": city, "country": country, "isLan": is_lan,
                "tier": tier, "tierLabel": TOURNAMENT_TIERS.get(tier, str(tier)),
                "ersFund": ers_fund, "hasErs": len(v) > TOUR_ERS and v[TOUR_ERS].kind == "int",
                "logoKey": v[TOUR_LOGO].value if len(v) > TOUR_LOGO and v[TOUR_LOGO].kind == "str" else "",
                "value": v[TOUR_PRIZE].value,
            })
    return sorted(rows, key=lambda r: -r["value"])


def api_income(save):
    _, _, _, sponsors = sponsor_rewards(save)
    shop = gear_list(save, SHOP) or []
    gear_by_slot = {}
    for _, g, _ in shop:
        gear_by_slot.setdefault(str(g["slot"]), []).append(
            {"id": g["id"], "label": f"{g['name']} ({g['brand']}) {g['stars']:.1f}★", "stars": g["stars"]})
    for rows in gear_by_slot.values():
        rows.sort(key=lambda r: (-r["stars"], r["label"]))
    return {"team": save.team_name, "sponsors": sponsors, "availableSponsors": sponsor_catalog(save),
            "tournaments": tournaments(save), "countries": sorted(save.countries), "gearBySlot": gear_by_slot}


def income_edits(save, body):
    edits = {}
    if body.get("rewards") or body.get("goalProgress") or body.get("rewardItems"):
        money, items, progress, _ = sponsor_rewards(save)
        for key, value in (body.get("rewards") or {}).items():
            try:
                si, oi = (int(x) for x in str(key).split(":"))
            except ValueError:
                raise UserError("Unknown sponsor objective.")
            if (si, oi) not in money:
                raise UserError("Unknown sponsor objective.")
            edits[money[(si, oi)][1]] = Raw(pack(int(check_number(value, 0, 2_000_000_000, "Reward"))))
        for key, value in (body.get("goalProgress") or {}).items():
            try:
                si, oi = (int(x) for x in str(key).split(":"))
            except ValueError:
                raise UserError("Unknown sponsor objective.")
            if (si, oi) not in progress:
                raise UserError("Unknown sponsor objective.")
            edits[progress[(si, oi)]] = Raw(pack(int(check_number(value, 0, 2_000_000_000, "Progress"))))
        if body.get("rewardItems"):
            shop = gear_list(save, SHOP) or []
            slot_of = {g["id"]: g["slot"] for _, g, _ in shop}
            for key, value in body["rewardItems"].items():
                try:
                    si, oi = (int(x) for x in str(key).split(":"))
                except ValueError:
                    raise UserError("Unknown sponsor objective.")
                if (si, oi) not in items:
                    raise UserError("Unknown item reward.")
                want_slot, path = items[(si, oi)]
                item_id = str(value)
                if slot_of.get(item_id) != want_slot:
                    raise UserError("The selected item does not match this reward slot.")
                edits[path] = Raw(pack(item_id))
    if body.get("prizes"):
        allowed = {r["key"] for r in tournaments(save)}
        for key, value in body["prizes"].items():
            if int(key) not in allowed:
                raise UserError("Unknown tournament.")
            edits[(TOURNAMENTS, int(key), TOUR_PRIZE)] = Raw(pack(int(check_number(value, 0, 2_000_000_000, "Prize pool"))))
    if body.get("tournamentEdits"):
        section = save.doc.section(TOURNAMENTS)
        allowed = {r["key"] for r in tournaments(save)}
        for key, patch in body["tournamentEdits"].items():
            try:
                ti = int(key)
            except (TypeError, ValueError):
                raise UserError("Unknown tournament.")
            if ti not in allowed or not isinstance(patch, dict):
                raise UserError("Unknown tournament.")
            v = section.value[ti].value
            if "name" in patch:
                name = str(patch["name"]).strip()
                if not name or len(name.encode("utf-8")) > 120:
                    raise UserError("Tournament name must be 1–120 characters.")
                edits[(TOURNAMENTS, ti, TOUR_NAME)] = Raw(pack(name))
            if "city" in patch:
                city = str(patch["city"]).strip()
                if len(city.encode("utf-8")) > 80:
                    raise UserError("City name is too long.")
                edits[(TOURNAMENTS, ti, TOUR_CITY)] = Raw(pack(city))
            if "country" in patch:
                country = str(patch["country"]).strip()
                cur_c = v[TOUR_COUNTRY].value if v[TOUR_COUNTRY].kind == "str" else ""
                if country and country != cur_c and country not in save.countries:
                    raise UserError("Select a country from the list (or leave blank).")
                edits[(TOURNAMENTS, ti, TOUR_COUNTRY)] = Raw(pack(country))
            if "isLan" in patch:
                edits[(TOURNAMENTS, ti, TOUR_LAN)] = Raw(pack(bool(patch["isLan"])))
            if "tier" in patch:
                try:
                    tv = int(patch["tier"])
                except (TypeError, ValueError):
                    raise UserError("Invalid tournament tier.")
                if tv not in TOURNAMENT_TIERS:
                    raise UserError("Invalid tournament tier.")
                edits[(TOURNAMENTS, ti, TOUR_TIER)] = Raw(pack(tv))
            if "ersFund" in patch:
                if len(v) <= TOUR_ERS or v[TOUR_ERS].kind != "int":
                    raise UserError("ERS fund has an unexpected format on this tournament.")
                ev = int(check_number(patch["ersFund"], 0, 10_000, "ERS fund"))
                edits[(TOURNAMENTS, ti, TOUR_ERS)] = Raw(pack(ev))
    return edits


def map_training(save, team_index=None):
    """{field: {map: index in map}} and list for the UI, or (None, []) if the format is unexpected."""
    team = save.team(team_index)
    where = {}
    for f in T_MAP_TRAINING:
        if f >= len(team) or team[f].kind != "map":
            return None, []
        kv = team[f].value
        if any(kv[j].kind != "int" or kv[j + 1].kind != "float" for j in range(0, len(kv), 2)):
            return None, []
        where[f] = {kv[j].value: j + 1 for j in range(0, len(kv), 2)}
    kv = team[T_MAP_TRAINING[0]].value
    shown = [{"key": kv[j].value, "name": MAP_NAMES[kv[j].value] if 0 <= kv[j].value < len(MAP_NAMES) else f"Map {kv[j].value}",
              "value": round(kv[j + 1].value, 1)} for j in range(0, len(kv), 2)]
    return where, sorted(shown, key=lambda m: m["key"])


def map_edits(save, body, team_index=None, field_name="maps"):
    if not body.get(field_name):
        return {}
    where, _ = map_training(save, team_index)
    if where is None:
        raise UserError("Map training has an unexpected format and cannot be edited.")
    edits = {}
    for key, value in body[field_name].items():
        k = int(key)
        v = float(check_number(value, 0, 100, "Map training"))
        if k not in where[T_MAP_TRAINING[0]]:
            raise UserError("Unknown map.")
        for f in T_MAP_TRAINING:
            if k in where[f]:
                edits[save.team_path(f, team_index) + (where[f][k],)] = Raw(pack(v))
    return edits


def gear_list(save, section):
    """[(nr, info, node)] for udstyret i en sektion, eller None hvis det ser anderledes ud end ventet.
    En ting: [mærke, navn, id, stjerner, -, plads, pris, 20 bonus-floats (7..26), -, dato]."""
    s = save.doc.section(section)
    if s.kind != "array":
        return None
    out = []
    for i, x in enumerate(s.value):
        v = x.value if x.kind == "array" else []
        if len(v) < 8 or [v[n].kind for n in (0, 1, 2, 3, 5, 6)] != ["str", "str", "str", "float", "int", "int"]:
            return None
        bonuses = {}
        for b, bname in enumerate(BONUS_NAMES):
            idx = 7 + b
            if idx < len(v) and v[idx].kind == "float" and v[idx].value > 0.0005:
                bonuses[bname] = round(v[idx].value, 3)
        out.append((i, {"key": i, "id": v[2].value, "brand": v[0].value, "name": v[1].value,
                        "stars": round(v[3].value, 1), "slot": v[5].value, "price": v[6].value,
                        "bonuses": bonuses}, x))
    return out


def api_gear_stock_best(store, save, body):
    """Læg det bedste udstyr fra hver plads i dit lager (sektion 14) gratis uden at skifte udstyr i brug."""
    shop, owned, _ = gear_sections(save)
    best_by_slot = {}
    for _, g, node in shop:
        sl = g["slot"]
        if sl not in GEAR_SLOTS:
            continue
        prev = best_by_slot.get(sl)
        if prev is None or (g["stars"], g["price"]) > (prev[0]["stars"], prev[0]["price"]):
            best_by_slot[sl] = (g, node)
    data = save.doc.data
    have = [raw_of(data, node) for _, _, node in owned]
    have_ids = {g["id"] for _, g, _ in owned}
    added = 0
    for g, node in best_by_slot.values():
        if g["id"] not in have_ids:
            have.append(raw_of(data, node))
            have_ids.add(g["id"])
            added += 1
    if not added:
        raise UserError("You already own the best item in every slot.")
    return {"backup": store.write(save, body.get("stamp"), {(OWNED,): Raw(pack(have))}), "added": added}


def gear_sections(save):
    shop, owned, equipped = (gear_list(save, s) for s in (SHOP, OWNED, EQUIPPED))
    if not shop or owned is None or equipped is None:
        raise UserError("Gear has an unexpected format (you may need to open the shop in game at least once).")
    return shop, owned, equipped


def api_gear(save):
    shop, owned, equipped = gear_sections(save)
    worn = {g["slot"]: g for _, g, _ in equipped}
    slots = [{"slot": slot, "label": label, "equipped": worn[slot]["id"] if slot in worn else "",
              "bonuses": worn[slot]["bonuses"] if slot in worn else {}} for slot, label in GEAR_SLOTS.items()]
    return {"slots": slots, "owned": len(owned), "shop": [g for _, g, _ in shop]}


def gear_edits(save, body):
    edits = {}
    if body.get("gear"):
        shop, owned, equipped = gear_sections(save)
        catalogue = {g["id"]: (g, node) for _, g, node in shop}
        data = save.doc.data
        worn = [[g["slot"], raw_of(data, node)] for _, g, node in equipped]
        have = [raw_of(data, node) for _, _, node in owned]
        have_ids = {g["id"] for _, g, _ in owned}
        for slot, item_id in body["gear"].items():
            if str(item_id) not in catalogue or catalogue[str(item_id)][0]["slot"] != int(slot):
                raise UserError("That item does not exist in the shop for this slot.")
            g, node = catalogue[str(item_id)]
            raw = raw_of(data, node)
            for w in worn:
                if w[0] == g["slot"]:
                    w[1] = raw
                    break
            else:
                worn.append([g["slot"], raw])
            if g["id"] not in have_ids:
                have.append(raw)
                have_ids.add(g["id"])
        edits[(EQUIPPED,)] = Raw(pack([w[1] for w in worn]))
        edits[(OWNED,)] = Raw(pack(have))
    if body.get("shopPrices"):
        shop, _, _ = gear_sections(save)
        keys = {i for i, _, _ in shop}
        for key, value in body["shopPrices"].items():
            if int(key) not in keys:
                raise UserError("Unknown shop item.")
            edits[(SHOP, int(key), I_PRICE)] = Raw(pack(int(check_number(value, 0, 2_000_000_000, "Price"))))
    if body.get("gearBoost"):
        if body.get("gear"):
            raise UserError("Save your gear selection first, then apply the bonus boost.")
        factor = float(check_number(body["gearBoost"].get("factor"), 1, 5, "Bonus boost (×)"))
        _, owned, equipped = gear_sections(save)
        worn_ids = {g["id"] for _, g, _ in equipped}
        before = len(edits)
        # Only your own copies (equipped + owned) are modified; the shop catalogue is untouched.
        for section, items in ((EQUIPPED, equipped), (OWNED, owned)):
            for i, g, node in items:
                if g["id"] not in worn_ids:
                    continue
                v = node.value
                for idx in range(7, 7 + len(BONUS_NAMES)):
                    if idx < len(v) and v[idx].kind == "float" and v[idx].value > 0.0005:
                        edits[(section, i, idx)] = Raw(pack(float(min(v[idx].value * factor, 100.0))))
        if len(edits) == before:
            raise UserError("Your equipped gear has no stat bonuses to boost.")
    return edits


# ---------------------------------------------------------------- potential, flags, transfers, ERS, overview
def potential_edits(save, p, value):
    """Edit player potential / ceiling (10-100 % -> 0.1-1.0 in fields 62, 65 and 58)."""
    if p["staff"]:
        raise UserError("Potential only applies to players.")
    base = (p["s"], p["i"])
    f = save.doc.record(*base).value
    if len(f) <= P_FIXED_POTENTIAL or f[P_FIXED_POTENTIAL].kind != "float":
        raise UserError("This player's potential has an unexpected format and cannot be edited.")
    v = float(check_number(value, 10, 100, "Potential / Ceiling (%)") / 100.0)
    raw = Raw(pack(v))
    edits = {base + (P_FIXED_POTENTIAL,): raw}
    for idx in (P_POTENTIAL, P_CEILING):
        if len(f) > idx and f[idx].kind in ("float", "nil"):
            edits[base + (idx,)] = raw
    return edits


def player_flags(save, p):
    """Status for transfer requests, wage demands, transfer lock and retirement (players only)."""
    if p["staff"]:
        return None
    f = save.doc.record(p["s"], p["i"]).value
    if len(f) <= P_TRANSFER_LOCK:
        return None
    reason_id = f[P_TRANSFER_REASON].value if f[P_TRANSFER_REASON].kind == "int" else 0
    wants = f[P_WANTS_TRANSFER].kind == "bool" and f[P_WANTS_TRANSFER].value is True
    wage_pending = f[P_WAGE_PENDING].kind == "bool" and f[P_WAGE_PENDING].value is True
    wage_penalty = f[P_WAGE_PENALTY].kind == "bool" and f[P_WAGE_PENALTY].value is True
    wage_quote = f[P_WAGE_QUOTE].value if f[P_WAGE_QUOTE].kind == "int" else 0
    return {
        "wantsTransfer": wants,
        "transferReason": TRANSFER_REASONS.get(reason_id, f"Reason {reason_id}") if reason_id else "",
        "transferExpiry": read_date(f[P_TRANSFER_EXPIRY]),
        "wageDemand": wage_pending or wage_penalty or wage_quote > 0,
        "wagePending": wage_pending,
        "wagePenalty": wage_penalty,
        "wageQuote": wage_quote,
        "transferLock": read_date(f[P_TRANSFER_LOCK]),
        "willRetire": f[P_WILL_RETIRE].kind == "bool" and f[P_WILL_RETIRE].value is True,
        "retireDate": read_date(f[P_RETIRE_DATE]),
        "retired": f[P_RETIRED].kind == "bool" and f[P_RETIRED].value is True,
    }


def clear_flags_edits(save, p, what):
    """Nulstil transferønske, lønkrav, transferlås eller pension for en spiller."""
    if p["staff"]:
        return {}
    base = (p["s"], p["i"])
    f = save.doc.record(*base).value
    if len(f) <= P_TRANSFER_LOCK:
        return {}
    if what not in ("transfer", "wage", "lock", "retire", "unretire", "all"):
        raise UserError("Unknown action.")
    edits = {}
    if what in ("transfer", "all"):
        if (f[P_WANTS_TRANSFER].kind == "bool" and f[P_WANTS_TRANSFER].value) or read_date(f[P_TRANSFER_EXPIRY]) \
                or (f[P_TRANSFER_REASON].kind == "int" and f[P_TRANSFER_REASON].value != 0):
            if f[P_WANTS_TRANSFER].kind == "bool":
                edits[base + (P_WANTS_TRANSFER,)] = Raw(pack(False))
            if f[P_TRANSFER_EXPIRY].kind == "ext":
                edits[base + (P_TRANSFER_EXPIRY,)] = EMPTY_DATE_RAW
            if f[P_TRANSFER_REASON].kind == "int":
                edits[base + (P_TRANSFER_REASON,)] = Raw(pack(0))
    if what in ("wage", "all"):
        has_wage = ((f[P_WAGE_PENDING].kind == "bool" and f[P_WAGE_PENDING].value)
                    or (f[P_WAGE_PENALTY].kind == "bool" and f[P_WAGE_PENALTY].value)
                    or (f[P_WAGE_QUOTE].kind == "int" and f[P_WAGE_QUOTE].value != 0)
                    or read_date(f[P_WAGE_FIRE]) or read_date(f[P_WAGE_COOLDOWN]))
        if has_wage:
            for idx in (P_WAGE_PENDING, P_WAGE_PENALTY):
                if f[idx].kind == "bool":
                    edits[base + (idx,)] = Raw(pack(False))
            for idx in (P_WAGE_FIRE, P_WAGE_COOLDOWN):
                if f[idx].kind == "ext":
                    edits[base + (idx,)] = EMPTY_DATE_RAW
            if f[P_WAGE_QUOTE].kind == "int":
                edits[base + (P_WAGE_QUOTE,)] = Raw(pack(0))
    if what in ("lock", "all"):
        if read_date(f[P_TRANSFER_LOCK]):
            edits[base + (P_TRANSFER_LOCK,)] = EMPTY_DATE_RAW
    if what in ("retire", "unretire", "all"):
        has_retire = ((f[P_WILL_RETIRE].kind == "bool" and f[P_WILL_RETIRE].value)
                      or (f[P_EARLY_RETIRE].kind == "bool" and f[P_EARLY_RETIRE].value)
                      or read_date(f[P_RETIRE_DATE])
                      or any(f[idx].kind == "int" and f[idx].value != -1
                             for idx in (P_RETIRE_MONTH, P_RETIRE_LETTER, P_RETIRE_BEFORE, P_RETIRE_LEFT)))
        if has_retire or (what == "unretire" and f[P_RETIRED].kind == "bool" and f[P_RETIRED].value):
            for idx in (P_WILL_RETIRE, P_EARLY_RETIRE):
                if f[idx].kind == "bool":
                    edits[base + (idx,)] = Raw(pack(False))
            for idx in (P_RETIRE_MONTH, P_RETIRE_LETTER, P_RETIRE_BEFORE, P_RETIRE_LEFT):
                if f[idx].kind == "int":
                    edits[base + (idx,)] = Raw(pack(-1))
            if f[P_RETIRE_DATE].kind == "ext":
                edits[base + (P_RETIRE_DATE,)] = EMPTY_DATE_RAW
            if what == "unretire" and f[P_RETIRED].kind == "bool":
                edits[base + (P_RETIRED,)] = Raw(pack(False))
    return edits


def api_clear_flags(store, save, body):
    p = save.person(body.get("ref", ""))
    edits = clear_flags_edits(save, p, str(body.get("what", "")))
    if not edits:
        raise UserError("There was nothing to clear for this player.")
    return {"backup": store.write(save, body.get("stamp"), edits), "ref": p["ref"]}


def map_entries(save, section, value_kind):
    """{key: (value index in map, value node)} or None if section format is unexpected."""
    if section >= len(save.doc.top) - 1:
        return None
    node = save.doc.section(section)
    if node.kind != "map":
        return None
    kv = node.value
    out = {}
    for j in range(0, len(kv), 2):
        if kv[j].kind != "str" or kv[j + 1].kind != value_kind:
            return None
        out[kv[j].value] = (j + 1, kv[j + 1])
    return out


def transfer_sections(save):
    """Read and validate transfer list sections (6, 36, 38, 45, 55, 56)."""
    if PRICELIST_LOANS >= len(save.doc.top) - 1:
        raise UserError("Transfer list was not found in this save file.")
    plist = save.doc.section(PRICELIST)
    loans_node = save.doc.section(PRICELIST_LOANS)
    frozen = map_entries(save, PRICELIST_FROZEN, "int")
    original = map_entries(save, PRICELIST_ORIGINAL, "int")
    asking = map_entries(save, PRICELIST_ASKING, "int")
    added = map_entries(save, PRICELIST_ADDED, "ext")
    if plist.kind != "array" or any(x.kind != "str" for x in plist.value) or frozen is None:
        raise UserError("The transfer list has an unexpected format and cannot be read.")
    loans = {x.value for x in loans_node.value if x.kind == "str"} if loans_node.kind == "array" else set()
    return [x.value for x in plist.value], frozen, original or {}, asking or {}, added or {}, loans


def api_transfers(save):
    names, frozen, original, asking, added, loans = transfer_sections(save)
    rows = []
    seen = set()
    for nick in names:
        if nick in seen or nick not in frozen:
            continue
        seen.add(nick)
        p = save.by_id.get(nick)
        role = ""
        if p and not p["staff"]:
            r_node = save.doc.record(p["s"], p["i"]).value[P_ROLE]
            role = CHOICES["role"][2].get(r_node.value, "") if r_node.kind == "int" else ""
        price = frozen[nick][1].value
        orig = original[nick][1].value if nick in original else None
        rows.append({
            "nick": nick, "ref": p["ref"] if p else "", "team": p["team"] if p else "",
            "teamName": save.team_name_of(p["team"]) if p and p["team"] else "Free",
            "country": p["country"] if p else "",
            "rating": p["rating"] if p else 0, "role": role, "loan": nick in loans,
            "price": price, "originalPrice": orig,
            "added": read_date(added[nick][1]) if nick in added else None,
        })
    rows.sort(key=lambda r: (-r["price"], r["nick"].lower()))
    return {"team": save.team_name, "count": len(rows), "loans": sum(1 for r in rows if r["loan"]), "rows": rows}


def transfer_edits(save, body):
    if not body.get("transferPrices"):
        return {}
    _, frozen, original, asking, _, _ = transfer_sections(save)
    edits = {}
    for nick, value in body["transferPrices"].items():
        if nick not in frozen:
            raise UserError(f"Player '{nick}' is not on the transfer list.")
        price = int(check_number(value, 0, 2_000_000_000, f"Transfer price for {nick}"))
        raw = Raw(pack(price))
        edits[(PRICELIST_FROZEN, frozen[nick][0])] = raw
        if nick in original:
            edits[(PRICELIST_ORIGINAL, original[nick][0])] = raw
        if nick in asking:
            edits[(PRICELIST_ASKING, asking[nick][0])] = raw
    return edits


def team_ers(save, team_index=None):
    """(nuværende ERS-point, sti i holdet, sti i sektion 69[2]) eller (None, None, None)."""
    team = save.team(team_index)
    tag = text_or_empty(team[T_TAG])
    if T_ERS >= len(team) or team[T_ERS].kind != "array" or not team[T_ERS].value:
        return None, None, None
    arr = team[T_ERS].value[0]
    if arr.kind != "array" or not arr.value or arr.value[-1].kind != "float":
        return None, None, None
    team_path = save.team_path(T_ERS, team_index) + (0, len(arr.value) - 1)
    standings_path = None
    if STANDINGS < len(save.doc.top) - 1:
        s69 = save.doc.section(STANDINGS)
        if s69.kind == "array" and len(s69.value) > 2 and s69.value[2].kind == "map":
            kv = s69.value[2].value
            for j in range(0, len(kv), 2):
                if kv[j].kind == "str" and kv[j].value == tag and kv[j + 1].kind == "int":
                    standings_path = (STANDINGS, 2, j + 1)
                    break
    return round(arr.value[-1].value, 1), team_path, standings_path


def ers_edits(save, body, team_index=None):
    if "ers" not in body or body["ers"] in (None, ""):
        return {}
    _, team_path, standings_path = team_ers(save, team_index)
    if team_path is None:
        raise UserError("ERS points have an unexpected format and cannot be edited.")
    v = float(check_number(body["ers"], 0, 3000, "ERS Points"))
    edits = {team_path: Raw(pack(v))}
    if standings_path is not None:
        edits[standings_path] = Raw(pack(int(round(v))))
    return edits


def pick_fields(data, offset, wanted):
    """Afkod kun bestemte feltindeks i en post og spring resten over (hurtigt på 6000+ spillere)."""
    n, pos = container_header(data, offset)
    hi = max(wanted)
    out = {}
    for idx in range(min(n, hi + 1)):
        if idx in wanted:
            node = parse(data, pos)
            out[idx] = node
            pos = node.end
        else:
            pos = skip(data, pos)
    return out


def age_on(birth_iso, game_iso):
    if not birth_iso:
        return None
    try:
        b = datetime.date.fromisoformat(birth_iso)
        g = datetime.date.fromisoformat(game_iso)
        return g.year - b.year - ((g.month, g.day) < (b.month, b.day))
    except ValueError:
        return None


def contract_wage(node):
    if not node or node.kind != "array" or len(node.value) <= 7:
        return 0
    h = node.value[7]
    if h.kind == "array" and h.value and h.value[0].kind == "array" and h.value[0].value:
        last = h.value[0].value[-1]
        if last.kind == "float":
            return round(last.value)
    return 0


def clear_injury_edits(save, p):
    """Når en person sættes til Active (4), ryddes aktiv skade/sygdom i felt 13[1]."""
    base = (p["s"], p["i"])
    f = save.doc.record(*base).value
    if len(f) > 13 and f[13].kind == "array" and len(f[13].value) > 1 \
            and f[13].value[1].kind == "array" and f[13].value[1].value:
        return {base + (13, 1): Raw(pack([]))}
    return {}


def api_overview(save):
    """Samlet oversigt over alle spillere, hold og staff med sorterbare ratings (caches pr. indlæsning)."""
    if save._overview_cache is not None:
        return save._overview_cache
    doc, data = save.doc, save.doc.data
    roles_map = CHOICES["role"][2]
    titles_map = CHOICES["title"][2]
    p_wanted = {5, 10, 11, 13, 18, 23, P_WANTS_TRANSFER, P_RETIRED, P_WILL_RETIRE, P_TITLE, P_TRANSFER_LOCK, P_FIXED_POTENTIAL}
    players = []
    for i in range(doc.count(SQUAD)):
        p = save.people[i]
        f = pick_fields(data, doc.records[SQUAD][i], p_wanted)
        birth = read_date(f[10]) if 10 in f else None
        title_id = f[P_TITLE].value if P_TITLE in f and f[P_TITLE].kind == "int" else 0
        st_val = f[13].value[0].value if 13 in f and f[13].kind == "array" and f[13].value and f[13].value[0].kind == "int" else 4
        players.append({
            "ref": p["ref"], "nick": p["nick"], "team": p["team"],
            "teamName": save.team_name_of(p["team"]) if p["team"] else "Free",
            "country": text_or_empty(f[5]) if 5 in f else "",
            "age": age_on(birth, save.game_date),
            "role": roles_map.get(f[18].value, "") if 18 in f and f[18].kind == "int" else "",
            "igl": 23 in f and f[23].kind == "bool" and f[23].value is True,
            "rating": p["rating"], "titleId": title_id, "title": titles_map.get(title_id, ""),
            "potential": round(f[P_FIXED_POTENTIAL].value * 100) if P_FIXED_POTENTIAL in f and f[P_FIXED_POTENTIAL].kind == "float" else None,
            "wage": contract_wage(f.get(11)),
            "status": st_val,
            "wantsTransfer": P_WANTS_TRANSFER in f and f[P_WANTS_TRANSFER].kind == "bool" and f[P_WANTS_TRANSFER].value is True,
            "transferLock": bool(read_date(f[P_TRANSFER_LOCK])) if P_TRANSFER_LOCK in f else False,
            "willRetire": P_WILL_RETIRE in f and f[P_WILL_RETIRE].kind == "bool" and f[P_WILL_RETIRE].value is True,
            "retired": P_RETIRED in f and f[P_RETIRED].kind == "bool" and f[P_RETIRED].value is True,
            "free": p["free"],
        })
    s_wanted = {5, 10, 11}
    staff_rows = []
    squad_count = doc.count(SQUAD)
    for i in range(doc.count(STAFF)):
        p = save.people[squad_count + i]
        f = pick_fields(data, doc.records[STAFF][i], s_wanted)
        birth = read_date(f[10]) if 10 in f else None
        staff_rows.append({
            "ref": p["ref"], "nick": p["nick"], "full": p["full"], "role": p["role"], "team": p["team"],
            "teamName": save.team_name_of(p["team"]) if p["team"] else "Free",
            "country": text_or_empty(f[5]) if 5 in f else "",
            "age": age_on(birth, save.game_date),
            "rating": p["rating"], "wage": contract_wage(f.get(11)), "free": p["free"],
        })
    parents = parent_team_map(save)
    teams = []
    for tn in doc.section(TEAMS).value:
        t = tn.value
        ers_arr = t[T_ERS].value[0].value if T_ERS < len(t) and t[T_ERS].kind == "array" and t[T_ERS].value and t[T_ERS].value[0].kind == "array" else []
        ers_val = round(ers_arr[-1].value, 1) if ers_arr and ers_arr[-1].kind == "float" else 0.0
        t_tag, t_name = text_or_empty(t[T_TAG]), text_or_empty(t[T_NAME])
        is_acad = T_IS_ACADEMY < len(t) and t[T_IS_ACADEMY].kind == "bool" and t[T_IS_ACADEMY].value is True
        parent = parents.get(t_name) or parents.get(t_tag)
        teams.append({
            "tag": t_tag, "name": t_name,
            "country": text_or_empty(t[3]),
            "logoKey": text_or_empty(t[19]) if len(t) > 19 else "",
            "rating": round(t[T_RATING].value, 2) if t[T_RATING].kind == "float" else 0.0,
            "pr": t[T_PR].value if t[T_PR].kind == "int" else 0,
            "ers": ers_val,
            "rank": t[T_PREV_RANK].value if T_PREV_RANK < len(t) and t[T_PREV_RANK].kind == "int" else 9999,
            "squad": len(t[T_SQUAD].value) if t[T_SQUAD].kind == "array" else 0,
            "staff": len(t[T_STAFF].value) if t[T_STAFF].kind == "array" else 0,
            "budget": t[9].value if t[9].kind == "int" else 0,
            "isAcademy": is_acad, "parentName": parent["name"] if parent else "",
            "mine": t_tag == save.tag,
        })
    teams.sort(key=lambda x: (-x["ers"], x["rank"], x["name"].lower()))
    save._overview_cache = {"myTag": save.tag, "team": save.team_name, "players": players, "teams": teams, "staff": staff_rows}
    return save._overview_cache


# ---------------------------------------------------------------- startopstilling, transferliste +/-, karriere, holdtræning, alle hold
def team_lineup(save, team_index=None):
    """Liste af spillere i holdets trup med markering af startopstillingen (5 spillere)."""
    team = save.team(team_index)
    starters = {x.value for x in team[T_LINEUP].value if x.kind == "str"}
    roles_map = CHOICES["role"][2]
    rows = []
    for x in team[T_SQUAD].value:
        if x.kind != "str":
            continue
        nick = x.value
        p = save.by_id.get(nick)
        role, igl = "", False
        if p and not p["staff"]:
            f = save.doc.record(p["s"], p["i"]).value
            role = roles_map.get(f[P_ROLE].value, "") if f[P_ROLE].kind == "int" else ""
            igl = len(f) > 23 and f[23].kind == "bool" and f[23].value is True
        rows.append({"nick": nick, "ref": p["ref"] if p else "", "role": role, "igl": igl,
                     "country": p["country"] if p else "",
                     "rating": p["rating"] if p else 0, "starter": nick in starters})
    return rows


def team_staff(save, team_index=None):
    """List of staff members employed by the team."""
    team = save.team(team_index)
    rows = []
    for x in team[T_STAFF].value:
        if x.kind != "str":
            continue
        sid = x.value
        p = save.by_id.get(sid)
        rows.append({
            "id": sid, "nick": p["nick"] if p else sid, "full": p["full"] if p else "",
            "ref": p["ref"] if p else "", "role": p["role"] if p else "",
            "country": p["country"] if p else "", "rating": p["rating"] if p else 0,
            "me": p["me"] if p else False,
        })
    return rows


def parent_team_map(save):
    """Map academy team name/tag -> {'tag', 'name'} of its parent organization."""
    parents = {}
    for tn in save.doc.section(TEAMS).value:
        t = tn.value
        an = text_or_empty(t[T_ACADEMY_NAME]) if T_ACADEMY_NAME < len(t) else ""
        if an:
            parents[an] = {"tag": text_or_empty(t[T_TAG]), "name": text_or_empty(t[T_NAME])}
    return parents


def academy_index_of(save, team_index=None):
    """Return the section-10 index of a team's academy team, or None if it has no academy."""
    team = save.team(team_index)
    an = text_or_empty(team[T_ACADEMY_NAME]) if T_ACADEMY_NAME < len(team) else ""
    if not an:
        return None
    return save.team_by_tag.get(an)


def academy_summary_list(save):
    """Summary rows for every academy team in the save, sorted by ERS descending."""
    parents = parent_team_map(save)
    rows = []
    for i, tn in enumerate(save.doc.section(TEAMS).value):
        t = tn.value
        if not (T_IS_ACADEMY < len(t) and t[T_IS_ACADEMY].kind == "bool" and t[T_IS_ACADEMY].value is True):
            continue
        t_tag, t_name = text_or_empty(t[T_TAG]), text_or_empty(t[T_NAME])
        ers_val, _, _ = team_ers(save, i)
        rank = t[T_PREV_RANK].value if T_PREV_RANK < len(t) and t[T_PREV_RANK].kind == "int" else 9999
        parent = parents.get(t_name) or parents.get(t_tag)
        total_budget = sum(t[idx].value for idx, _ in TEAM_BUDGETS.values() if idx < len(t) and t[idx].kind == "int")
        rows.append({
            "tag": t_tag, "name": t_name, "country": text_or_empty(t[3]),
            "logoKey": text_or_empty(t[19]) if len(t) > 19 else "",
            "parentTag": parent["tag"] if parent else "", "parentName": parent["name"] if parent else "",
            "rank": rank, "ers": ers_val if ers_val is not None else 0.0,
            "squad": len(t[T_SQUAD].value) if t[T_SQUAD].kind == "array" else 0,
            "staff": len(t[T_STAFF].value) if t[T_STAFF].kind == "array" else 0,
            "budget": total_budget,
        })
    rows.sort(key=lambda r: (-r["ers"], r["rank"], r["name"].lower()))
    return rows


def lineup_edits(save, nicks, team_index=None):
    team = save.team(team_index)
    squad = [x.value for x in team[T_SQUAD].value if x.kind == "str"]
    if not isinstance(nicks, list) or any(not isinstance(x, str) for x in nicks):
        raise UserError("Invalid starting lineup.")
    chosen = list(dict.fromkeys(nicks))
    expected = min(5, len(squad))
    if len(chosen) != expected or any(x not in squad for x in chosen):
        raise UserError(f"Select exactly {expected} players from the squad for the starting lineup.")
    edits = {save.team_path(T_LINEUP, team_index): Raw(pack(chosen))}
    chosen_set = set(chosen)
    for nick in squad:
        p = save.by_id.get(nick)
        if not p or p["staff"]:
            continue
        base = (p["s"], p["i"])
        f = save.doc.record(*base).value
        if len(f) <= P_BENCHED_SINCE:
            continue
        if nick in chosen_set:
            if read_date(f[P_BENCHED_SINCE]):
                edits[base + (P_BENCHED_SINCE,)] = EMPTY_DATE_RAW
            if f[P_BENCH_WEEKS].kind == "int" and f[P_BENCH_WEEKS].value != 0:
                edits[base + (P_BENCH_WEEKS,)] = Raw(pack(0))
        else:
            if not read_date(f[P_BENCHED_SINCE]) and f[P_BENCHED_SINCE].kind == "ext":
                edits[base + (P_BENCHED_SINCE,)] = pack_date(save.game_date)
    return edits


def api_lineup(store, save, body):
    tag = body.get("teamTag")
    ti = save.team_by_tag.get(tag) if tag else save.team_idx
    if ti is None:
        raise UserError("Unknown team.")
    edits = lineup_edits(save, body.get("starters"), ti)
    return {"backup": store.write(save, body.get("stamp"), edits)}


def rebuild_map(data, node, updates=None, remove=None):
    """Rebuild a MessagePack map, reusing unchanged entries byte-for-byte."""
    remove = set(remove or ())
    updates = dict(updates or {})
    entries = {}
    kv = node.value
    for j in range(0, len(kv), 2):
        k = kv[j].value
        if k in remove:
            continue
        if k in updates:
            entries[raw_of(data, kv[j])] = updates.pop(k)
        else:
            entries[raw_of(data, kv[j])] = raw_of(data, kv[j + 1])
    for k, v in updates.items():
        entries[k] = v
    return Raw(pack(entries))


def api_transfer_add(store, save, body):
    """Add a player to the transfer list (sale or loan) at any price."""
    p = save.person(body.get("ref", ""))
    if p["staff"]:
        raise UserError("Only players can be placed on the transfer list.")
    if p["free"]:
        raise UserError("Free agents cannot be placed on the transfer list — sign them directly instead.")
    nick = p["id"]
    names, frozen, original, _, _, loans = transfer_sections(save)
    if nick in names or nick in frozen:
        raise UserError(f"{nick} is already on the transfer list.")
    price = int(check_number(body.get("price", 0), 0, 2_000_000_000, "Price"))
    loan = bool(body.get("loan"))
    data = save.doc.data
    plist_node = save.doc.section(PRICELIST)
    edits = {
        (PRICELIST,): Raw(pack([raw_of(data, x) for x in plist_node.value] + [nick])),
        (PRICELIST_ADDED,): rebuild_map(data, save.doc.section(PRICELIST_ADDED), {nick: pack_date(save.game_date)}),
        (PRICELIST_FROZEN,): rebuild_map(data, save.doc.section(PRICELIST_FROZEN), {nick: price}),
    }
    if loan:
        loans_node = save.doc.section(PRICELIST_LOANS)
        if loans_node.kind != "array":
            raise UserError("The loan list has an unexpected format.")
        edits[(PRICELIST_LOANS,)] = Raw(pack([raw_of(data, x) for x in loans_node.value] + [nick]))
    else:
        orig_node = save.doc.section(PRICELIST_ORIGINAL)
        if orig_node.kind == "map":
            edits[(PRICELIST_ORIGINAL,)] = rebuild_map(data, orig_node, {nick: price})
    return {"backup": store.write(save, body.get("stamp"), edits), "nick": nick}


def api_transfer_remove(store, save, body):
    """Remove a player from the transfer list (and associated price/date maps)."""
    nick = str(body.get("nick", "")).strip()
    names, frozen, original, asking, added, loans = transfer_sections(save)
    if nick not in names and nick not in frozen:
        raise UserError(f"Player '{nick}' is not on the transfer list.")
    data = save.doc.data
    edits = {}
    plist_node = save.doc.section(PRICELIST)
    edits[(PRICELIST,)] = Raw(pack([raw_of(data, x) for x in plist_node.value if x.value != nick]))
    for sec in (PRICELIST_ADDED, PRICELIST_FROZEN, PRICELIST_SUITOR, PRICELIST_ORIGINAL, PRICELIST_ASKING):
        if sec < len(save.doc.top) - 1 and save.doc.section(sec).kind == "map":
            node = save.doc.section(sec)
            if any(node.value[j].value == nick for j in range(0, len(node.value), 2)):
                edits[(sec,)] = rebuild_map(data, node, remove={nick})
    if nick in loans and save.doc.section(PRICELIST_LOANS).kind == "array":
        ln = save.doc.section(PRICELIST_LOANS)
        edits[(PRICELIST_LOANS,)] = Raw(pack([raw_of(data, x) for x in ln.value if x.value != nick]))
    return {"backup": store.write(save, body.get("stamp"), edits), "nick": nick}


def career_settings(save):
    """Karriereindstillinger i top-level sektioner (47, 50, 53, 54, 74)."""
    n_top = len(save.doc.top) - 1
    out = {}
    if UNDISMISSABLE < n_top and save.doc.section(UNDISMISSABLE).kind == "bool":
        out["undismissable"] = save.doc.section(UNDISMISSABLE).value is True
    if COMPATRIOTS_ONLY < n_top and save.doc.section(COMPATRIOTS_ONLY).kind == "bool":
        out["compatriotsOnly"] = save.doc.section(COMPATRIOTS_ONLY).value is True
    if FREEZE_AI_MONTHS < n_top and save.doc.section(FREEZE_AI_MONTHS).kind == "int":
        out["freezeAiMonths"] = save.doc.section(FREEZE_AI_MONTHS).value
    if NEXT_LOAN_DATE < n_top and save.doc.section(NEXT_LOAN_DATE).kind == "ext":
        out["nextLoanDate"] = read_date(save.doc.section(NEXT_LOAN_DATE)) or ""
    if RELEASED_BANS < n_top and save.doc.section(RELEASED_BANS).kind == "array":
        out["releasedBans"] = len(save.doc.section(RELEASED_BANS).value)
    for key, sec in (("bankruptcy", BANKRUPTCY), ("inactivity", INACTIVITY)):
        v = save.doc.section(sec).value if sec < n_top and save.doc.section(sec).kind == "array" else None
        if v and len(v) == 3 and [x.kind for x in v] == ["int", "ext", "bool"]:
            out[key] = {"stage": v[0].value, "date": read_date(v[1]) or "", "ended": v[2].value is True}
    v = save.doc.section(LAWSUIT).value if LAWSUIT < n_top and save.doc.section(LAWSUIT).kind == "array" else None
    if v and len(v) == 6 and [x.kind for x in v] == ["int"] * 4 + ["array"] * 2:
        out["lawsuit"] = {"daysSince": v[0].value, "interval": v[1].value, "thisYear": v[2].value,
                          "pending": len(v[5].value)}
    return out


def career_edits(save, body):
    c = body.get("career")
    if not c:
        return {}
    cur = career_settings(save)
    edits = {}
    if "undismissable" in c:
        if "undismissable" not in cur:
            raise UserError("The 'Undismissable manager' setting was not found in this save file.")
        edits[(UNDISMISSABLE,)] = Raw(pack(bool(c["undismissable"])))
    if "compatriotsOnly" in c:
        if "compatriotsOnly" not in cur:
            raise UserError("The 'Compatriots only' setting was not found in this save file.")
        edits[(COMPATRIOTS_ONLY,)] = Raw(pack(bool(c["compatriotsOnly"])))
    if "freezeAiMonths" in c:
        if "freezeAiMonths" not in cur:
            raise UserError("AI transfer freeze was not found in this save file.")
        edits[(FREEZE_AI_MONTHS,)] = Raw(pack(int(check_number(c["freezeAiMonths"], 0, 24, "AI transfer freeze (months)"))))
    if "nextLoanDate" in c:
        if "nextLoanDate" not in cur:
            raise UserError("Loan request cooldown was not found in this save file.")
        val = str(c["nextLoanDate"] or "").strip()
        if not val:
            edits[(NEXT_LOAN_DATE,)] = EMPTY_DATE_RAW
        else:
            edits[(NEXT_LOAN_DATE,)] = encode_field("date", None, val, "Next loan request date")
    if c.get("clearReleasedBans") and cur.get("releasedBans", 0) > 0:
        edits[(RELEASED_BANS,)] = Raw(pack([]))
    if c.get("resetBankruptcy"):
        if "bankruptcy" not in cur:
            raise UserError("Bankruptcy data has an unexpected format.")
        edits.update({(BANKRUPTCY, 0): Raw(pack(0)), (BANKRUPTCY, 1): EMPTY_DATE_RAW, (BANKRUPTCY, 2): Raw(pack(False))})
    if c.get("resetInactivity"):
        g = save.doc.section(GLOBALS).value
        if "inactivity" not in cur or not g or g[0].kind != "ext":
            raise UserError("Inactivity data has an unexpected format.")
        # Last match = today's in-game date so the countdown restarts.
        edits.update({(INACTIVITY, 0): Raw(pack(0)), (INACTIVITY, 1): raw_of(save.doc.data, g[0]),
                      (INACTIVITY, 2): Raw(pack(False))})
    if "lawsuitInterval" in c or c.get("resetLawsuits"):
        if "lawsuit" not in cur:
            raise UserError("Lawsuit data has an unexpected format.")
        if "lawsuitInterval" in c:
            edits[(LAWSUIT, 1)] = Raw(pack(int(check_number(c["lawsuitInterval"], 1, 3650, "Days between lawsuits"))))
        if c.get("resetLawsuits"):
            edits.update({(LAWSUIT, 0): Raw(pack(0)), (LAWSUIT, 2): Raw(pack(0))})
    return edits


def api_training_overview(save):
    """Team-wide training plan matrix across all trainers (section 23)."""
    entries = training_entries(save)
    if entries is None:
        raise UserError("The training plan has an unexpected format.")
    trainers, seen_t = [], set()
    for e in entries:
        tid = e[0]
        if tid in seen_t:
            continue
        flag = trainer_flag(save, tid)
        if flag not in TRAINERS:
            continue
        seen_t.add(tid)
        options, count, _ = TRAINERS[flag]
        trainers.append({"trainer": tid, "name": save.by_id[tid]["nick"], "role": STAFF_ROLES[flag],
                         "count": count, "options": [[k, NAMES[k]] for k in options]})
    starters = {x.value for x in save.team()[T_LINEUP].value if x.kind == "str"}
    players = []
    for nick in [x.value for x in save.team()[T_SQUAD].value if x.kind == "str"]:
        p = save.by_id.get(nick)
        role = ""
        if p and not p["staff"]:
            rn = save.doc.record(p["s"], p["i"]).value[P_ROLE]
            role = CHOICES["role"][2].get(rn.value, "") if rn.kind == "int" else ""
        plans = {}
        for t in trainers:
            mine = next((e for e in entries if e[0] == t["trainer"] and e[1] == nick), None)
            plans[t["trainer"]] = mine[2] if mine else []
        players.append({"nick": nick, "ref": p["ref"] if p else "", "role": role,
                        "starter": nick in starters, "plans": plans})
    return {"team": save.team_name, "trainers": trainers, "players": players}


def team_training_edits(save, body):
    """Update multiple players' training plans at once. teamTraining: {'nick::trainer_id': [picks]}."""
    wanted = body.get("teamTraining")
    if not wanted:
        return {}
    entries = training_entries(save)
    if entries is None:
        raise UserError("The training plan has an unexpected format.")
    squad = {x.value for x in save.team()[T_SQUAD].value if x.kind == "str"}
    for key, picks in wanted.items():
        if "::" not in str(key):
            raise UserError("Invalid training change.")
        nick, tid = str(key).split("::", 1)
        if nick not in squad:
            raise UserError(f"Player '{nick}' is not on your team.")
        flag = trainer_flag(save, tid)
        if flag not in TRAINERS:
            raise UserError("Unknown trainer.")
        options, default_count, _ = TRAINERS[flag]
        mine = next((e for e in entries if e[0] == tid and e[1] == nick), None)
        need = len(mine[2]) if mine else default_count
        picks = [int(x) for x in picks]
        if len(picks) != need or len(set(picks)) != len(picks) or any(k not in options for k in picks):
            what = "1 attribute" if need == 1 else f"{need} different attributes"
            raise UserError(f"Select {what} for {nick} under {save.by_id[tid]['nick']}.")
        if mine:
            mine[2], mine[3] = picks, None
        else:
            entries = add_player_training(save, entries, nick, None)
            next(e for e in entries if e[0] == tid and e[1] == nick)[2] = picks
    return training_edit(entries)


def api_team_detail(save, tag):
    """Read all editable fields of any team (among all 534 teams)."""
    ti = save.team_by_tag.get(tag)
    if ti is None:
        raise UserError("Unknown team.")
    team = save.team(ti)
    fields = [field_info(save, key, team[index], label, kind)
              for key, (index, label, kind) in CLUB_FIELDS.items()
              if team[index].kind == ("int" if kind in ("int100", "int10k") else "str")]
    budgets = [{"key": k, "label": label, "value": team[idx].value}
               for k, (idx, label) in TEAM_BUDGETS.items() if idx < len(team) and team[idx].kind == "int"]
    ers_val, _, _ = team_ers(save, ti)
    rank = team[T_PREV_RANK].value if T_PREV_RANK < len(team) and team[T_PREV_RANK].kind == "int" else None
    rating = round(team[T_RATING].value, 2) if team[T_RATING].kind == "float" else 0.0
    t_tag, t_name = text_or_empty(team[T_TAG]), text_or_empty(team[T_NAME])
    is_acad = T_IS_ACADEMY < len(team) and team[T_IS_ACADEMY].kind == "bool" and team[T_IS_ACADEMY].value is True
    parents = parent_team_map(save) if is_acad else {}
    parent = parents.get(t_name) or parents.get(t_tag)
    acad_idx = academy_index_of(save, ti)
    acad_team = save.team(acad_idx) if acad_idx is not None else None
    return {
        "tag": t_tag, "name": t_name, "country": text_or_empty(team[3]),
        "logoKey": text_or_empty(team[19]) if len(team) > 19 else "", "mine": ti == save.team_idx,
        "isAcademy": is_acad, "parentTeam": parent,
        "academyTag": text_or_empty(acad_team[T_TAG]) if acad_team else "",
        "academyName": text_or_empty(acad_team[T_NAME]) if acad_team else "",
        "rank": rank, "rating": rating, "ers": ers_val, "fields": fields, "budgets": budgets,
        "maps": map_training(save, ti)[1], "lineup": team_lineup(save, ti), "staff": team_staff(save, ti),
    }


def any_team_edits(save, body):
    tag = body.get("teamTag")
    if not tag:
        return {}
    ti = save.team_by_tag.get(tag)
    if ti is None:
        raise UserError("Unknown team.")
    team = save.team(ti)
    edits = {}
    for key, value in (body.get("teamFields") or {}).items():
        if key == "ers":
            edits.update(ers_edits(save, {"ers": value}, ti))
            continue
        if key not in CLUB_FIELDS:
            raise UserError("Unknown team field.")
        index, label, kind = CLUB_FIELDS[key]
        expected = "int" if kind in ("int100", "int10k") else "str"
        if team[index].kind != expected:
            raise UserError(f"{label} has an unexpected format and cannot be edited.")
        edits[save.team_path(index, ti)] = encode_field(kind, team[index], value, label, save, limit=200)
    for key, value in (body.get("teamBudgets") or {}).items():
        if key not in TEAM_BUDGETS:
            raise UserError("Unknown team budget.")
        idx, label = TEAM_BUDGETS[key]
        if team[idx].kind != "int":
            raise UserError(f"{label} has an unexpected format.")
        edits[save.team_path(idx, ti)] = Raw(pack(int(check_number(value, 0, 2_000_000_000, label))))
    edits.update(map_edits(save, body, ti, "teamMaps"))
    return edits


POSTS = {"/api/save": api_save, "/api/sign": api_sign, "/api/create": api_create, "/api/createStaff": api_create_staff,
         "/api/team": api_team, "/api/release": api_release, "/api/move": api_move, "/api/restore": api_restore,
         "/api/clearFlags": api_clear_flags, "/api/lineup": api_lineup, "/api/mapPool": api_map_pool,
         "/api/transferAdd": api_transfer_add, "/api/transferRemove": api_transfer_remove,
         "/api/sponsorSign": api_sponsor_sign, "/api/sponsorDrop": api_sponsor_drop,
         "/api/sponsorResetGoal": api_sponsor_reset_goal,
         "/api/sponsorCompleteAll": api_sponsor_complete_all, "/api/sponsorClaim": api_sponsor_claim,
         "/api/gearStockBest": api_gear_stock_best}


def make_server(store, port=0):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, status, body, kind="application/json; charset=utf-8", cache="no-store"):
            raw = body if isinstance(body, bytes) else json.dumps(body).encode()
            try:
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", cache)
                self.end_headers()
                self.wfile.write(raw)
            except ConnectionError:
                pass  # siden blev lukket eller genindlæst undervejs

        def handle_api(self, body):
            url = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            # Only this PC, and only a page with the right token.
            if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                return self.reply(403, {"error": "Invalid address."})
            if url.path == "/" and body is None:
                with open(os.path.join(HERE, "editor.html"), "rb") as f:
                    return self.reply(200, f.read(), "text/html; charset=utf-8")
            if url.path == "/api/asset" and body is None:
                if self.headers.get("X-Token") != TOKEN and q.get("token") != TOKEN:
                    return self.reply(403, {"error": "Invalid token."})
                path, _ = store.assets.resolve(q.get("type", ""), q.get("key", ""))
                if not path:
                    return self.reply(404, {"error": "Asset not found."})
                try:
                    with open(path, "rb") as f:
                        raw = f.read()
                except OSError:
                    return self.reply(404, {"error": "Asset not found."})
                mime = IMAGE_MIME.get(os.path.splitext(path)[1].lower(), "application/octet-stream")
                return self.reply(200, raw, mime, cache="private, max-age=60")
            if self.headers.get("X-Token") != TOKEN:
                return self.reply(403, {"error": "Open the editor using the link printed in the terminal."})
            if url.path == "/api/ping":
                self.server.alive()
                return self.reply(200, {"ok": True})
            if url.path == "/api/bye":
                self.server.goodbye()
                return self.reply(200, {"ok": True})
            try:
                if url.path == "/api/assets":
                    if q.get("refresh") == "1":
                        store.assets.refresh()
                    return self.reply(200, store.assets.manifest())
                if url.path == "/api/assetUpload" and body is not None:
                    return self.reply(200, store.assets.save_custom(
                        body.get("type", ""), body.get("key", ""), body.get("data", ""), body.get("altKeys") or ()))
                if url.path == "/api/assetCopy" and body is not None:
                    return self.reply(200, store.assets.copy_existing(
                        body.get("type", ""), body.get("key", ""),
                        body.get("sourceType") or body.get("type", ""), body.get("sourceKey", ""),
                        body.get("altKeys") or ()))
                if url.path == "/api/assetReset" and body is not None:
                    return self.reply(200, store.assets.reset_custom(
                        body.get("type", ""), body.get("key", ""), body.get("altKeys") or ()))
                if url.path == "/api/slots":
                    return self.reply(200, store.slots())
                if url.path == "/api/saveStamp":
                    return self.reply(200, store.save_stamp(q.get("slot", "")))
                if url.path == "/api/saveDir":
                    if body is not None:
                        return self.reply(200, store.set_save_dir(body.get("path", "")))
                    return self.reply(200, store.save_dir_info())
                if url.path == "/api/update":
                    return self.reply(200, self.update(body, q))
                if url.path == "/api/changelog":
                    try:
                        with open(os.path.join(HERE, "CHANGELOG.md"), encoding="utf-8") as f:
                            return self.reply(200, {"version": updater.VERSION, "text": f.read()})
                    except OSError:
                        return self.reply(200, {"version": updater.VERSION, "text": ""})
                save = store.load(q.get("slot", ""))
                with store.lock:
                    if url.path == "/api/people":
                        result = {"stamp": str(save.stamp), "team": save.team_name, "gameDate": save.game_date,
                                  "defaultEnd": default_end(save), "takenRoles": taken_roles(save),
                                  "people": api_people(save, q.get("q", ""), q.get("scope", "team"))}
                    elif url.path == "/api/person":
                        result = describe(save, save.person(q.get("ref", "")))
                    elif url.path == "/api/finances":
                        result = api_club(save)
                    elif url.path == "/api/income":
                        result = api_income(save)
                    elif url.path == "/api/gear":
                        result = api_gear(save)
                    elif url.path == "/api/transfers":
                        result = api_transfers(save)
                    elif url.path == "/api/overview":
                        result = api_overview(save)
                    elif url.path == "/api/training":
                        result = api_training_overview(save)
                    elif url.path == "/api/teamDetail":
                        result = api_team_detail(save, q.get("tag", ""))
                    elif url.path == "/api/backups":
                        result = store.backups(save.slot_id)
                    elif url.path == "/api/backupDiff":
                        result = store.backup_diff(save.slot_id, q.get("file", ""))
                    elif body is not None and url.path in POSTS:
                        result = POSTS[url.path](store, save, body)
                        if store.current is save:  # siden skal kende filens nye tidsstempel
                            result["stamp"] = str(save.stamp)
                    else:
                        return self.reply(404, {"error": "Not found."})
                self.reply(200, result)
            except (UserError, updater.UpdateError) as e:
                self.reply(400, {"error": str(e)})
            except Exception as e:
                self.reply(500, {"error": f"Unexpected error: {type(e).__name__}: {e}. Nothing was saved."})

        def update(self, body, q):
            """GET: version info, release notes and news. POST {action: "install"} or {checkUpdates: bool}."""
            settings = read_settings()
            if body is not None and "checkUpdates" in body:
                settings["checkUpdates"] = bool(body["checkUpdates"])
                if store.real:
                    write_settings(settings)
            enabled = settings.get("checkUpdates", True)
            base = {"current": updater.VERSION, "enabled": enabled, "canInstall": updater.can_install(HERE)}
            if body is not None and body.get("action") == "install":
                if not base["canInstall"]:
                    raise UserError("This is a developer copy (git). Update it with git instead.")
                with store.lock:  # no save can run while files are replaced
                    previous = updater.install(HERE, updater.check(force=True))
                self.server.restart = True
                threading.Timer(0.8, self.server.shutdown).start()
                return dict(base, installed=True, previous=previous)
            if not enabled:
                return base
            return dict(base, **updater.check(force=q.get("force") == "1"))

        def do_GET(self):
            self.handle_api(None)

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", 0))
                if length < 0 or length > 8 * 1024 * 1024:
                    return self.reply(400, {"error": "Request is too large."})
                body = json.loads(self.rfile.read(length))
            except (ValueError, json.JSONDecodeError):
                return self.reply(400, {"error": "Invalid request."})
            self.handle_api(body if isinstance(body, dict) else {})

    class Server(ThreadingHTTPServer):
        allow_reuse_address = False
        # Let a save in progress finish before the program exits.
        daemon_threads = False
        block_on_close = True
        auto_close = False  # stop when the last editor window closes (not in test mode)
        restart = False  # set after an update: start the new version when this one stops
        last_ping = 0.0

        def alive(self):
            self.last_ping = time.monotonic()

        def goodbye(self):
            """A window closed. Stop unless a window pings within the grace period (reload, other window)."""
            if not self.auto_close:
                return
            bye = time.monotonic()

            def check():
                if self.last_ping < bye:
                    self.shutdown()
            threading.Timer(CLOSE_GRACE_SECONDS, check).start()

    return Server(("127.0.0.1", port), Handler)


def load_token():
    """Samme nøgle ved hver start, så en åben side virker igen efter genstart."""
    path = os.path.join(HERE, "editor.token")
    if not os.path.isfile(path):
        with open(path, "w") as f:
            f.write(secrets.token_urlsafe(16))
    with open(path) as f:
        return f.read().strip()


TOKEN = load_token()


def app_browsers():
    """Chromium browsers that can show the editor as its own app window, best first: Chrome, Edge, Brave, Chromium."""
    if os.name == "nt":
        pf, pf86, local = (os.environ.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"))
        paths = [os.path.join(base, *rest) for rest in (("Google", "Chrome", "Application", "chrome.exe"),
                                                        ("Microsoft", "Edge", "Application", "msedge.exe"),
                                                        ("BraveSoftware", "Brave-Browser", "Application", "brave.exe"))
                 for base in (pf, pf86, local) if base]
    elif sys.platform == "darwin":
        paths = [f"/Applications/{app}.app/Contents/MacOS/{app}"
                 for app in ("Google Chrome", "Microsoft Edge", "Brave Browser", "Chromium")]
    else:
        paths = [shutil.which(n) or "" for n in ("google-chrome", "google-chrome-stable", "microsoft-edge",
                                                  "microsoft-edge-stable", "brave-browser", "chromium", "chromium-browser")]
    return [p for p in paths if p and os.path.isfile(p)]


def open_browser(address):
    """Open the editor in its own app window (no address bar or tabs). Falls back to a normal browser tab."""
    kw = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 1  # SW_SHOWNORMAL: never inherit a hidden window from pythonw
        kw["startupinfo"] = si
    else:
        kw["start_new_session"] = True
    for exe in app_browsers():
        try:
            subprocess.Popen([exe, f"--app={address}", "--window-size=1440,920"], **kw)
            return
        except Exception:
            pass
    try:
        os.startfile(address)
    except Exception:
        webbrowser.open(address)


def already_running():
    import urllib.request
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}/api/slots", headers={"X-Token": TOKEN})
        with urllib.request.urlopen(req, timeout=1.5) as r:
            return r.status == 200
    except Exception:
        return False


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    test_root = args[0] if args else None
    no_browser = "--no-browser" in sys.argv  # used when restarting after an update: the window is already open
    if not test_root and already_running():
        address = f"http://127.0.0.1:{PORT}/#{TOKEN}"
        if sys.stdout:
            print("The editor is already running — opening:", address, flush=True)
        open_browser(address)
        sys.exit(0)
    # Test copies get a random port so they can never be confused with the real editor.
    try:
        store = Store(test_root) if test_root else Store(initial_save_dir(), real=True)
        server = make_server(store, 0 if test_root else PORT)
    except OSError:
        sys.exit("The editor is already running (port 8765 is in use). Close the existing window or press Ctrl+C first.")
    address = f"http://127.0.0.1:{server.server_port}/#{TOKEN}"
    if sys.stdout:
        print("EM26 Save Editor is running. Open:", address, flush=True)
        print("Close the editor window or press Ctrl+C to stop.", flush=True)
    if not test_root:
        server.auto_close = True
        if not no_browser:
            threading.Timer(0.25, open_browser, args=(address,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    server.server_close()  # waits for a save in progress
    if server.restart and not test_root:  # an update was installed: start the new version
        subprocess.Popen([sys.executable, os.path.join(HERE, "editor.py"), "--no-browser"], cwd=HERE)
