"""Læser og skriver Esports Manager 2026's gemte spil (MessagePack).

Filen er stor (ca. 19 MB), så den læses dovent: ved indlæsning findes kun hvor
hver sektion og hver spiller/staff-post starter. En post afkodes først, når den
bruges, og en ændring rører kun de bytes, der faktisk ændres.
"""
import bisect, datetime, struct

EPOCH = datetime.datetime(1970, 1, 1)
EMPTY_DATE = bytes.fromhex("00000000fffffff1886e0900")  # 01-01-0001, spillets "ingen dato"
LAZY_SECTIONS = (9, 21)  # spillere og staff: læses post for post

_FIXED = {0xca: ">f", 0xcb: ">d", 0xcc: ">B", 0xcd: ">H", 0xce: ">I", 0xcf: ">Q",
          0xd0: ">b", 0xd1: ">h", 0xd2: ">i", 0xd3: ">q"}
# Antal bytes for værdier med fast længde (inkl. typebyten).
_SIZE = [0] * 256
for _c in list(range(0x00, 0x80)) + list(range(0xe0, 0x100)) + [0xc0, 0xc2, 0xc3]:
    _SIZE[_c] = 1
for _c, _n in {0xca: 5, 0xcb: 9, 0xcc: 2, 0xcd: 3, 0xce: 5, 0xcf: 9, 0xd0: 2, 0xd1: 3, 0xd2: 5, 0xd3: 9,
               0xd4: 3, 0xd5: 4, 0xd6: 6, 0xd7: 10, 0xd8: 18}.items():
    _SIZE[_c] = _n


class FormatError(Exception):
    pass


class Node:
    __slots__ = ("kind", "value", "start", "end")

    def __init__(self, kind, value, start, end):
        self.kind, self.value, self.start, self.end = kind, value, start, end


def _uint(b, i, n):
    return int.from_bytes(b[i:i + n], "big")


def parse(b, i=0):
    """Afkod én værdi fra position i. Hver Node husker sin plads i filen."""
    c, s = b[i], i
    i += 1
    if c <= 0x7f:
        return Node("int", c, s, i)
    if c >= 0xe0:
        return Node("int", c - 256, s, i)
    if 0xa0 <= c <= 0xbf:
        n = c & 0x1f
        return Node("str", b[i:i + n].decode("utf-8", "replace"), s, i + n)
    if 0x90 <= c <= 0x9f:
        kind, n = "array", c & 0x0f
    elif 0x80 <= c <= 0x8f:
        kind, n = "map", (c & 0x0f) * 2
    elif c == 0xc0:
        return Node("nil", None, s, i)
    elif c in (0xc2, 0xc3):
        return Node("bool", c == 0xc3, s, i)
    elif c in _FIXED:
        fmt = _FIXED[c]
        return Node("float" if c in (0xca, 0xcb) else "int", struct.unpack_from(fmt, b, i)[0],
                    s, i + struct.calcsize(fmt))
    elif c in (0xd9, 0xda, 0xdb):
        w = 1 << (c - 0xd9)
        n = _uint(b, i, w)
        i += w
        return Node("str", b[i:i + n].decode("utf-8", "replace"), s, i + n)
    elif c in (0xc4, 0xc5, 0xc6):
        w = 1 << (c - 0xc4)
        n = _uint(b, i, w)
        i += w
        return Node("bin", b[i:i + n], s, i + n)
    elif c in (0xdc, 0xdd):
        w = 2 if c == 0xdc else 4
        kind, n = "array", _uint(b, i, w)
        i += w
    elif c in (0xde, 0xdf):
        w = 2 if c == 0xde else 4
        kind, n = "map", _uint(b, i, w) * 2
        i += w
    elif 0xd4 <= c <= 0xd8:
        n = 1 << (c - 0xd4)
        return Node("ext", (b[i], b[i + 1:i + 1 + n]), s, i + 1 + n)
    elif c in (0xc7, 0xc8, 0xc9):
        w = 1 << (c - 0xc7)
        n = _uint(b, i, w)
        i += w
        return Node("ext", (b[i], b[i + 1:i + 1 + n]), s, i + 1 + n)
    else:
        raise FormatError(f"unknown byte {c:#x} at {s}")
    items = []
    for _ in range(n):
        child = parse(b, i)
        items.append(child)
        i = child.end
    return Node(kind, items, s, i)


def skip(b, i):
    """Position lige efter værdien ved i, uden at afkode den (hurtigt)."""
    pending = 1
    size, uint = _SIZE, _uint
    while pending:
        pending -= 1
        c = b[i]
        n = size[c]
        if n:
            i += n
        elif 0xa0 <= c <= 0xbf:  # kort tekst
            i += 1 + (c & 0x1f)
        elif 0x90 <= c <= 0x9f:
            pending += c & 0x0f
            i += 1
        elif 0x80 <= c <= 0x8f:
            pending += (c & 0x0f) * 2
            i += 1
        elif c == 0xd9:
            i += 2 + b[i + 1]
        elif c in (0xda, 0xc5):
            i += 3 + uint(b, i + 1, 2)
        elif c in (0xdb, 0xc6):
            i += 5 + uint(b, i + 1, 4)
        elif c == 0xc4:
            i += 2 + b[i + 1]
        elif c == 0xdc:
            pending += uint(b, i + 1, 2)
            i += 3
        elif c == 0xdd:
            pending += uint(b, i + 1, 4)
            i += 5
        elif c == 0xde:
            pending += uint(b, i + 1, 2) * 2
            i += 3
        elif c == 0xdf:
            pending += uint(b, i + 1, 4) * 2
            i += 5
        elif c == 0xc7:
            i += 3 + b[i + 1]
        elif c == 0xc8:
            i += 4 + uint(b, i + 1, 2)
        elif c == 0xc9:
            i += 6 + uint(b, i + 1, 4)
        else:
            raise FormatError(f"unknown byte {c:#x} at {i}")
    return i


def container_header(b, i):
    """(antal elementer, position for første element) for en liste."""
    c = b[i]
    if 0x90 <= c <= 0x9f:
        return c & 0x0f, i + 1
    if c == 0xdc:
        return _uint(b, i + 1, 2), i + 3
    if c == 0xdd:
        return _uint(b, i + 1, 4), i + 5
    raise FormatError("expected a list")


# ---------------------------------------------------------------- skrivning
class Raw(bytes):
    """Færdigkodede bytes, der skal indsættes uændret."""


def pack(v):
    if isinstance(v, Raw):
        return bytes(v)
    if v is None:
        return b"\xc0"
    if v is True or v is False:
        return b"\xc3" if v else b"\xc2"
    if isinstance(v, int):
        if 0 <= v <= 0x7f:
            return bytes([v])
        if -32 <= v < 0:
            return bytes([v & 0xff])
        for c, fmt, lo, hi in ((0xcc, ">B", 0, 0xff), (0xcd, ">H", 0, 0xffff), (0xce, ">I", 0, 0xffffffff),
                               (0xd0, ">b", -0x80, 0x7f), (0xd1, ">h", -0x8000, 0x7fff),
                               (0xd2, ">i", -2 ** 31, 2 ** 31 - 1), (0xd3, ">q", -2 ** 63, 2 ** 63 - 1)):
            if lo <= v <= hi:
                return bytes([c]) + struct.pack(fmt, v)
    if isinstance(v, float):
        return b"\xca" + struct.pack(">f", v)  # spillet gemmer kommatal som float32
    if isinstance(v, str):
        raw = v.encode("utf-8")
        n = len(raw)
        if n < 32:
            return bytes([0xa0 | n]) + raw
        if n < 256:
            return bytes([0xd9, n]) + raw
        return bytes([0xda]) + n.to_bytes(2, "big") + raw
    if isinstance(v, (list, tuple)):
        n = len(v)
        head = bytes([0x90 | n]) if n < 16 else b"\xdc" + n.to_bytes(2, "big")
        return head + b"".join(pack(x) for x in v)
    if isinstance(v, dict):
        n = len(v)
        head = bytes([0x80 | n]) if n < 16 else b"\xde" + n.to_bytes(2, "big")
        return head + b"".join(pack(k) + pack(x) for k, x in v.items())
    raise TypeError(f"cannot encode {type(v).__name__}")


def read_date(node):
    """Tidsstempel -> 'ÅÅÅÅ-MM-DD', eller None hvis tom."""
    if node.kind != "ext" or node.value[0] != 255:
        return None
    raw = node.value[1]
    if len(raw) == 4:
        seconds = int.from_bytes(raw, "big")
    elif len(raw) == 8:
        seconds = int.from_bytes(raw, "big") & ((1 << 34) - 1)
    else:
        seconds = int.from_bytes(raw[4:], "big", signed=True)
    if seconds < -2208988800:  # før år 1900
        return None
    return (EPOCH + datetime.timedelta(seconds=seconds)).strftime("%Y-%m-%d")


def pack_date(text):
    date = datetime.datetime.strptime(str(text), "%Y-%m-%d")
    if not 1900 <= date.year <= 2100:
        raise ValueError("Date must be between 1900 and 2100.")
    seconds = int((date - EPOCH).total_seconds())
    if 0 <= seconds < 2 ** 32:
        return Raw(b"\xd6\xff" + seconds.to_bytes(4, "big"))
    return Raw(b"\xc7\x0c\xff" + bytes(4) + seconds.to_bytes(8, "big", signed=True))


def raw_of(data, node):
    return Raw(data[node.start:node.end])


# ---------------------------------------------------------------- dokument
class Doc:
    def __init__(self, data, top=None, records=None):
        self.data = data
        if top is None:
            count, i = container_header(data, 0)
            top = []
            records = {}
            for s in range(count):
                top.append(i)
                if s in LAZY_SECTIONS:
                    n, j = container_header(data, i)
                    offs = []
                    for _ in range(n):
                        offs.append(j)
                        j = skip(data, j)
                    offs.append(j)
                    records[s] = offs
                    i = j
                else:
                    i = skip(data, i)
            top.append(i)
            if i != len(data):
                raise FormatError("file does not end where expected")
        self.top, self.records = top, records
        self._sections, self._records = {}, {}

    def count(self, s):
        return len(self.records[s]) - 1

    def record(self, s, i):
        key = (s, i)
        node = self._records.get(key)
        if node is None:
            if len(self._records) > 400:
                self._records.clear()
            node = self._records[key] = parse(self.data, self.records[s][i])
        return node

    def head(self, s, i, fields):
        """De første felter i en post, uden at afkode resten."""
        n, j = container_header(self.data, self.records[s][i])
        out = []
        for _ in range(min(fields, n)):
            node = parse(self.data, j)
            out.append(node)
            j = node.end
        return out

    def section(self, s):
        if s in LAZY_SECTIONS:
            raise ValueError("large section must be read record by record")
        node = self._sections.get(s)
        if node is None:
            node = self._sections[s] = parse(self.data, self.top[s])
        return node

    def node(self, path):
        s = path[0]
        if s in LAZY_SECTIONS:
            n = self.record(s, path[1])
            rest = path[2:]
        else:
            n = self.section(s)
            rest = path[1:]
        for i in rest:
            n = n.value[i]
        return n

    def unit_of(self, offset):
        """Den sektion eller post, som en byte-position ligger i, som sti."""
        s = bisect.bisect_right(self.top, offset) - 1
        if s in LAZY_SECTIONS:
            offs = self.records[s]
            i = bisect.bisect_right(offs, offset) - 1
            if 0 <= i < len(offs) - 1:
                return (s, i)
            return None
        return (s,)

    def find_strings(self, text):
        """Stier til alle tekstværdier, der er præcis lig text."""
        pattern = pack(text)
        found, seen, pos = [], {}, self.data.find(pattern)
        while pos != -1:
            unit = self.unit_of(pos)
            if unit is not None:
                if unit not in seen:
                    seen[unit] = {}
                    stack = [(self.node(unit), unit)]
                    while stack:
                        n, p = stack.pop()
                        if n.kind in ("array", "map"):
                            stack.extend((c, p + (k,)) for k, c in enumerate(n.value))
                        elif n.kind == "str":
                            seen[unit][n.start] = p
                if pos in seen[unit] and self.node(seen[unit][pos]).value == text:
                    found.append(seen[unit][pos])
            pos = self.data.find(pattern, pos + 1)
        return found

    def apply(self, edits):
        """edits = {sti: Raw}. Returnerer et nyt, kontrolleret Doc."""
        spans = sorted((self.node(p).start, self.node(p).end, bytes(raw), p) for p, raw in edits.items())
        for a, b in zip(spans, spans[1:]):
            if a[1] > b[0]:
                raise FormatError("two edits overlap")
        parts, pos = [], 0
        for start, end, raw, _ in spans:
            parts += [self.data[pos:start], raw]
            pos = end
        parts.append(self.data[pos:])
        data = b"".join(parts)

        ends = [e for _, e, _, _ in spans]
        shift = [0]
        for start, end, raw, _ in spans:
            shift.append(shift[-1] + len(raw) - (end - start))

        def moved(o):
            k = bisect.bisect_right(ends, o)
            if k < len(spans) and spans[k][0] < o:  # inde i en ændret værdi
                raise FormatError("edit crosses a record boundary")
            return o + shift[k]

        top = [moved(o) for o in self.top]
        records = {s: [moved(o) for o in offs] for s, offs in self.records.items()}
        new = Doc(data, top, records)
        # Kontrollér hver ændret post/sektion: den skal afkodes og slutte præcis ved næste grænse.
        for unit in {p[:2] if p[0] in LAZY_SECTIONS else p[:1] for p in edits}:
            if unit[0] in LAZY_SECTIONS:
                s, i = unit
                if parse(data, records[s][i]).end != records[s][i + 1]:
                    raise FormatError("verification of modified record failed")
            elif parse(data, top[unit[0]]).end != top[unit[0] + 1]:
                raise FormatError("verification of modified section failed")
        return new
