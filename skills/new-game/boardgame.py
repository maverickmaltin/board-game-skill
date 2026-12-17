#!/usr/bin/env python3
"""The Board Game tool: a whole board game, or a roast deck, as one PDF you print at home.

  boardgame.py doctor                   what this computer has
  boardgame.py new "Sock Bandit" --idea "a game about my cat stealing socks"
  boardgame.py new "Roast of the Crew" --roast          a roast deck instead of a board game
  boardgame.py styles                   the looks a game can have
  boardgame.py check                    checks game.json: the counts, the rules, the words that won't fit
  boardgame.py print                    the whole game as one PDF, and preview.png (every page)
  boardgame.py print --only board,cards just those parts
  boardgame.py look board               a big picture of one part, to check it (cover, rules, board,
                                        cards, pieces, or card "Odd Sock")
  boardgame.py art                      the pictures a game can have, with a prompt for each
  boardgame.py status | list            the game you're on, or every game

Every command takes --game NAME to work on another game. Games live in ~/Documents/Board Games/
(set BOARDGAME_HOME to change it). Plain Python 3.9 or newer with nothing to install. The pictures
of the pages, for checking them, come from the Mac's own tools (or pdftoppm on Linux).
"""

import argparse
import datetime
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import unicodedata
import zlib
from pathlib import Path

VERSION = "1.0.0"
MM = 72 / 25.4
PAPER = {"letter": (612.0, 792.0), "a4": (595.28, 841.89)}
MARGIN = 0.375 * 72          # what home printers can reach
CARD_W, CARD_H = 63 * MM, 88 * MM   # poker size: fits standard card sleeves


# ---------------------------------------------------------------- basics

def out(tag, msg=""):
    print(f"{tag:<10} {msg}" if msg else tag, flush=True)


def die(msg):
    out("STOP", msg)
    sys.exit(1)


def read_json(path):
    path = Path(path)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        die(f"There's no {path.name} in {path.parent}.")
    except json.JSONDecodeError as e:
        die(f"{path} isn't valid JSON, at line {e.lineno}, column {e.colno}: {json_trouble(e)}")


def json_trouble(e):
    """What's wrong with a JSON file, in plain words."""
    before = e.doc[:e.pos].rstrip()
    after = e.doc[e.pos:e.pos + 1]
    if before.endswith(",") and (after in "}]" or e.msg.startswith("Expecting property name")):
        return "there's an extra comma just before this. The last thing in a list or a {} has no comma after it."
    if e.msg.startswith("Unterminated string"):
        return 'a piece of text starts here and never ends: a closing " is missing.'
    if e.pos >= len(e.doc.rstrip()):
        return "the file stops part-way through: something is missing at the end (often a closing } or ])."
    if e.msg.startswith("Invalid control character"):
        return "there's a line break inside a piece of text. Keep each piece of text on one line."
    if e.msg.startswith("Expecting ',' delimiter"):
        return "a comma is missing just before this."
    if e.msg.startswith("Expecting ':' delimiter"):
        return 'a colon is missing just before this, between a name and its value ("name": "Sock Bandit").'
    if e.msg.startswith("Expecting property name"):
        return 'a name here needs "double quotes" around it.'
    if e.msg.startswith("Expecting value"):
        return 'this isn\'t a value JSON understands. Text needs "double quotes", and true, false and numbers don\'t.'
    if e.msg.startswith("Extra data"):
        return "there's something after the end: the file should end with its last }."
    return e.msg + ". A missing comma or quote is the usual reason."


def write_json(path, data):
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def slugify(s):
    s = unicodedata.normalize("NFKD", re.sub(r"[’'`]", "", str(s))).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48].strip("-") or "game"


def short(t, n=32):
    """Text cut at a word, for messages."""
    t = " ".join(str(t or "").split())
    if len(t) <= n:
        return t
    cut = t[:n].rsplit(" ", 1)[0]
    return (cut if len(cut) > n // 2 else t[:n]).rstrip(",.;:") + "..."


def words(s):
    return len(re.findall(r"[\w’']+", str(s)))


def listing(xs):
    xs = [str(x) for x in xs]
    if not xs:
        return ""
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def plural(n, one, many=None):
    return f"{n} {one if n == 1 else (many or one + 's')}"


def home():
    h = os.environ.get("BOARDGAME_HOME")
    return Path(h).expanduser() if h else Path.home() / "Documents" / "Board Games"


def set_current(folder):
    home().mkdir(parents=True, exist_ok=True)
    (home() / ".current").write_text(folder.name, encoding="utf-8")


def all_games():
    h = home()
    return sorted((p.parent for p in h.glob("*/game.json")), key=lambda p: p.stat().st_mtime,
                  reverse=True) if h.is_dir() else []


def find_game(name):
    """A game by its folder, its folder's name, or its own name ("Sock Bandit")."""
    p = Path(name).expanduser()
    for cand in ([p] if p.is_absolute() else [home() / p, Path.cwd() / p]):
        cand = cand.parent if cand.is_file() else cand
        if (cand / "game.json").exists():
            return cand.resolve()
    want = slugify(name)
    for g in all_games():
        if g.name == want:
            return g.resolve()
        try:
            n = json.loads((g / "game.json").read_text(encoding="utf-8")).get("name", "")
        except (OSError, ValueError, AttributeError):
            continue
        if slugify(n) == want:
            return g.resolve()
    return None


def resolve_game(args, must=True):
    if getattr(args, "game", None):
        g = find_game(args.game)
        if not g:
            die(f'There\'s no game called "{args.game}". boardgame.py list shows every game.')
        set_current(g)
        return g
    cur = home() / ".current"
    if cur.exists():
        g = home() / cur.read_text(encoding="utf-8").strip()
        if (g / "game.json").exists():
            return g
    games = all_games()
    if games:
        out("GAME", f"the newest one, {games[0].name}")
        set_current(games[0])
        return games[0]
    if must:
        die('There\'s no game yet. Start one: boardgame.py new "Sock Bandit" --idea "a game about..."')
    return None


# ---------------------------------------------------------------- colours

def hexrgb(c, fallback=(0.1, 0.1, 0.1)):
    c = str(c or "").strip()
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", c)
    if m:
        v = m.group(1)
        return tuple(int(v[i:i + 2], 16) / 255 for i in (0, 2, 4))
    m = re.fullmatch(r"#?([0-9a-fA-F]{3})", c)
    if m:
        return tuple(int(ch * 2, 16) / 255 for ch in m.group(1))
    return fallback


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def lum(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ink_on(c):
    """Dark or white words, whichever reads on colour c."""
    return (1, 1, 1) if lum(c) < 0.6 else (0.09, 0.09, 0.11)


WHITE, BLACK = (1, 1, 1), (0, 0, 0)


# ---------------------------------------------------------------- the looks

STYLES = {
    "playful": {"about": "bright and friendly, rounded hand-drawn letters: family and party games",
                "bg": "#FFF7E8", "ink": "#2B2B3A",
                "colours": ["#FF6B6B", "#4D96FF", "#FFC93C", "#6BCB77", "#B983FF", "#FF9F45"],
                "display": ["playful", "heavy"]},
    "classic": {"about": "deep reds and golds, a serif like an old box game",
                "bg": "#F6EEDC", "ink": "#2A1F1A",
                "colours": ["#9E2A2B", "#2E5266", "#E0A526", "#3E7C59", "#6B4E71", "#C8553D"],
                "display": ["classic"]},
    "spooky": {"about": "midnight purples and oranges, old-script letters: horror, mystery, fantasy",
               "bg": "#1D1428", "ink": "#F3E9DC",
               "colours": ["#F15025", "#8E5FB4", "#3FA796", "#E0A458", "#C0392B", "#5C7AEA"],
               "display": ["spooky", "classic"]},
    "retro": {"about": "70s oranges and teals, chunky slab letters",
              "bg": "#FBF1DC", "ink": "#264653",
              "colours": ["#E76F51", "#2A9D8F", "#E9C46A", "#F4A261", "#264653", "#8AB17D"],
              "display": ["retro", "heavy"]},
    "sleek": {"about": "dark and modern, clean bold letters: strategy, sci-fi, heists",
              "bg": "#14161C", "ink": "#EEF0F4",
              "colours": ["#10B981", "#3B82F6", "#F59E0B", "#EF4444", "#A855F7", "#14B8A6"],
              "display": ["sleek", "heavy"]},
    "nature": {"about": "greens and earth colours, gentle letters: animals, gardens, adventures outdoors",
               "bg": "#F3EFE0", "ink": "#2F3B2B",
               "colours": ["#386641", "#BC4749", "#DDA15E", "#6A994E", "#457B9D", "#A98467"],
               "display": ["nature", "classic"]},
    "roast": {"about": "loud and hot: the roast deck",
              "bg": "#121212", "ink": "#FFFFFF",
              "colours": ["#FF3D00", "#7C4DFF", "#00C853", "#FFAB00", "#2979FF", "#FF4081"],
              "display": ["roast", "heavy"]},
}

# fonts: (file, the face in a collection), looked for in the usual font folders, first one that works
FONT_FILES = {
    "body": [("Avenir Next.ttc", "Regular"), ("Helvetica.ttc", None), ("Arial.ttf", None), ("arial.ttf", None)],
    "bold": [("Avenir Next.ttc", "Bold"), ("Arial Bold.ttf", None), ("arialbd.ttf", None)],
    "heavy": [("Avenir Next.ttc", "Heavy"), ("Arial Black.ttf", None), ("ariblk.ttf", None)],
    "symbols": [("Apple Symbols.ttf", None), ("seguisym.ttf", None), ("Menlo.ttc", None)],
    "playful": [("ChalkboardSE.ttc", "Bold"), ("MarkerFelt.ttc", "Wide"), ("Comic Sans MS Bold.ttf", None),
                ("comicbd.ttf", None), ("Arial Rounded Bold.ttf", None)],
    "classic": [("Georgia Bold.ttf", None), ("georgiab.ttf", None), ("Baskerville.ttc", "Bold")],
    "spooky": [("Luminari.ttf", None), ("Chalkduster.ttf", None), ("Herculanum.ttf", None)],
    "retro": [("Rockwell.ttc", "Bold"), ("Futura.ttc", "Bold"), ("ROCKB.TTF", None), ("rockb.ttf", None)],
    "sleek": [("Avenir Next.ttc", "Heavy"), ("Futura.ttc", "Bold"), ("segoeuib.ttf", None)],
    "nature": [("Optima.ttc", "Bold"), ("GillSans.ttc", "Bold"), ("georgiab.ttf", None)],
    "roast": [("Impact.ttf", None), ("impact.ttf", None), ("Arial Black.ttf", None), ("ariblk.ttf", None)],
}
FONT_NAMES = {  # Linux, and fonts you've installed
    "body": ["DejaVuSans.ttf", "LiberationSans-Regular.ttf", "NotoSans-Regular.ttf"],
    "bold": ["DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "NotoSans-Bold.ttf"],
    "heavy": ["DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"],
    "symbols": ["DejaVuSans.ttf", "NotoSansSymbols2-Regular.ttf"],
    "classic": ["DejaVuSerif-Bold.ttf", "LiberationSerif-Bold.ttf"],
}
FONT_DIRS = ["/System/Library/Fonts/", "/System/Library/Fonts/Supplemental/", "/Library/Fonts/",
             str(Path.home() / "Library/Fonts") + "/", "C:/Windows/Fonts/",
             str(Path.home() / "AppData/Local/Microsoft/Windows/Fonts") + "/"]
_FOUND = {}
_INDEX = None


def _font_index():
    global _INDEX
    if _INDEX is None:
        _INDEX = {}
        for root in ["/usr/share/fonts", "/usr/local/share/fonts", str(Path.home() / ".fonts"),
                     str(Path.home() / ".local/share/fonts")]:
            for dp, _dn, fns in os.walk(root):
                for fn in fns:
                    if fn.lower().endswith((".ttf", ".ttc")):
                        _INDEX.setdefault(fn.lower(), os.path.join(dp, fn))
    return _INDEX


def usable(f):
    g = f.cmap.get(ord("A")) if f.ok else None
    return f.ok and g is not None and bool(f.outline(g))


def find_font(role):
    """The font for a role, as a TTF that can draw its letters (or None)."""
    if role in _FOUND:
        return _FOUND[role]
    found = None
    for fn, face in FONT_FILES.get(role, []):
        for d in FONT_DIRS:
            p = Path(d + fn)
            if p.is_file():
                f = ttf(p, face)
                if usable(f):
                    found = f
                    break
        if found:
            break
    if not found:
        idx = _font_index()
        for fn in FONT_NAMES.get(role, []):
            if fn.lower() in idx:
                f = ttf(idx[fn.lower()])
                if usable(f):
                    found = f
                    break
    _FOUND[role] = found
    return found


def font_for(role):
    """A role's font, or the next best one: every game can always be drawn."""
    chain = {"heavy": ["heavy", "bold", "body"], "bold": ["bold", "body"], "body": ["body", "bold"],
             "symbols": ["symbols", "body"]}.get(role, [role, "heavy", "bold", "body"])
    for r in chain:
        f = find_font(r)
        if f:
            return f
    idx = _font_index()
    for p in sorted(idx.values()):
        f = ttf(p)
        if usable(f):
            return f
    die("This computer has no font the tool can draw with. On Linux: sudo apt install fonts-dejavu")


def display_font(style):
    for r in STYLES.get(style, STYLES["playful"])["display"]:
        f = find_font(r)
        if f:
            return f
    return font_for("heavy")


class TTF:
    """Enough of a TrueType font to measure text and, for the logos, to read each letter's outline.
    In a .ttc collection, face picks the font by part of its name ("Bold")."""

    def __init__(self, path, face=None):
        self.upm, self.adv, self.cmap, self.ok = 1000, [], {}, False
        self.name, self.glyf, self.loca = "", None, None
        try:
            self._load(Path(path).read_bytes(), face)
            self.ok = bool(self.adv and self.cmap)
        except Exception:
            self.ok = False

    @staticmethod
    def _tables(d, base):
        n = struct.unpack(">H", d[base + 4:base + 6])[0]
        t = {}
        for i in range(n):
            r = base + 12 + 16 * i
            t[d[r:r + 4].decode("latin-1")] = struct.unpack(">II", d[r + 8:r + 16])
        return t

    @staticmethod
    def _fullname(d, t):
        if "name" not in t:
            return ""
        no = t["name"][0]
        cnt, so = struct.unpack(">HH", d[no + 2:no + 6])
        best = (9, "")
        for k in range(cnt):
            pid, _eid, lid, nid, ln, of = struct.unpack(">6H", d[no + 6 + 12 * k:no + 18 + 12 * k])
            if nid != 4:
                continue
            raw = d[no + so + of:no + so + of + ln]
            rank = 0 if (pid, lid) == (3, 0x409) else 1 if (pid, lid) == (1, 0) else 2 if pid == 3 else 3
            if rank < best[0]:
                best = (rank, raw.decode("utf-16-be" if pid in (0, 3) else "latin-1", "replace"))
        return best[1]

    def _load(self, d, face):
        bases = [0]
        if d[:4] == b"ttcf":
            n = struct.unpack(">I", d[8:12])[0]
            bases = list(struct.unpack(f">{n}I", d[12:12 + 4 * n]))
        base, t = bases[0], self._tables(d, bases[0])
        if face and len(bases) > 1:
            want = [w.lower() for w in str(face).split()]
            best = None
            for b in bases:
                tb = self._tables(d, b)
                nm = self._fullname(d, tb).lower()
                parts = nm.replace("-", " ").split()
                if all(w in parts for w in want):
                    extra = len(parts) - len(want)
                    if best is None or extra < best[0]:
                        best = (extra, b, tb)
            if best:
                _e, base, t = best
        self.name = self._fullname(d, t)
        ho = t["head"][0]
        self.upm = struct.unpack(">H", d[ho + 18:ho + 20])[0] or 1000
        loc_long = struct.unpack(">h", d[ho + 50:ho + 52])[0] == 1
        hh = t["hhea"][0]
        nh = struct.unpack(">H", d[hh + 34:hh + 36])[0]
        mo = t["hmtx"][0]
        self.adv = [struct.unpack(">H", d[mo + 4 * i:mo + 4 * i + 2])[0] for i in range(nh)]
        if "glyf" in t and "loca" in t and "maxp" in t:
            ng = struct.unpack(">H", d[t["maxp"][0] + 4:t["maxp"][0] + 6])[0]
            lo = t["loca"][0]
            if loc_long:
                self.loca = list(struct.unpack(f">{ng + 1}I", d[lo:lo + 4 * (ng + 1)]))
            else:
                self.loca = [2 * x for x in struct.unpack(f">{ng + 1}H", d[lo:lo + 2 * (ng + 1)])]
            self.glyf = (d, t["glyf"][0])
        co = t["cmap"][0]
        nsub = struct.unpack(">H", d[co + 2:co + 4])[0]
        best = None
        for i in range(nsub):
            pid, eid, off = struct.unpack(">HHI", d[co + 4 + 8 * i:co + 12 + 8 * i])
            fmt = struct.unpack(">H", d[co + off:co + off + 2])[0]
            score = {(3, 10): 4, (0, 4): 4, (3, 1): 3, (0, 3): 3}.get((pid, eid), 1 if pid == 0 else 0)
            if fmt in (4, 12) and (best is None or score > best[0]):
                best = (score, co + off, fmt)
        if not best:
            return
        _s, so, fmt = best
        if fmt == 4:
            segx2 = struct.unpack(">H", d[so + 6:so + 8])[0]
            seg = segx2 // 2
            ends = struct.unpack(f">{seg}H", d[so + 14:so + 14 + segx2])
            starts = struct.unpack(f">{seg}H", d[so + 16 + segx2:so + 16 + 2 * segx2])
            deltas = struct.unpack(f">{seg}h", d[so + 16 + 2 * segx2:so + 16 + 3 * segx2])
            rpos = so + 16 + 3 * segx2
            ros = struct.unpack(f">{seg}H", d[rpos:rpos + segx2])
            for k in range(seg):
                s, e, dl, ro = starts[k], ends[k], deltas[k], ros[k]
                if s == 0xFFFF:
                    continue
                for c in range(s, min(e, 0xFFFF) + 1):
                    if ro == 0:
                        g = (c + dl) & 0xFFFF
                    else:
                        gp = rpos + 2 * k + ro + 2 * (c - s)
                        g = struct.unpack(">H", d[gp:gp + 2])[0]
                        if g:
                            g = (g + dl) & 0xFFFF
                    if g:
                        self.cmap[c] = g
        else:
            ng = struct.unpack(">I", d[so + 12:so + 16])[0]
            for k in range(ng):
                s, e, g0 = struct.unpack(">III", d[so + 16 + 12 * k:so + 28 + 12 * k])
                for c in range(s, min(e, 0x2FFFF) + 1):
                    self.cmap[c] = g0 + (c - s)

    def advance(self, g):
        return self.adv[g] if g < len(self.adv) else self.adv[-1]

    def width(self, text, size):
        if not self.ok:
            return len(text) * size * 0.56
        tot = 0.0
        for ch in text:
            g = self.cmap.get(ord(ch))
            tot += self.upm * 0.5 if g is None else self.advance(g)
        return tot * size / self.upm

    def outline(self, g, depth=0):
        """A glyph's contours in font units (y up): lists of (x, y, on_curve) points."""
        if not self.glyf or g + 1 >= len(self.loca) or depth > 6:
            return []
        d, go = self.glyf
        a, b = go + self.loca[g], go + self.loca[g + 1]
        if b <= a:
            return []
        nc = struct.unpack(">h", d[a:a + 2])[0]
        p = a + 10
        if nc >= 0:
            ends = struct.unpack(f">{nc}H", d[p:p + 2 * nc])
            p += 2 * nc
            ilen = struct.unpack(">H", d[p:p + 2])[0]
            p += 2 + ilen
            npts = (ends[-1] + 1) if nc else 0
            flags = []
            while len(flags) < npts:
                f = d[p]
                p += 1
                flags.append(f)
                if f & 8:
                    r = d[p]
                    p += 1
                    flags += [f] * r
            xs, ys = [], []
            for arr, short, same in ((xs, 2, 16), (ys, 4, 32)):
                v = 0
                for f in flags[:npts]:
                    if f & short:
                        dv = d[p]
                        p += 1
                        v += dv if f & same else -dv
                    elif not f & same:
                        v += struct.unpack(">h", d[p:p + 2])[0]
                        p += 2
                    arr.append(v)
            cons, s = [], 0
            for e in ends:
                cons.append([(xs[i], ys[i], bool(flags[i] & 1)) for i in range(s, e + 1)])
                s = e + 1
            return cons
        cons = []  # a composite glyph: other glyphs moved (and scaled) into place
        while True:
            fl, gi = struct.unpack(">HH", d[p:p + 4])
            p += 4
            if fl & 1:
                dx, dy = struct.unpack(">hh", d[p:p + 4])
                p += 4
            else:
                dx, dy = struct.unpack(">bb", d[p:p + 2])
                p += 2
            sx = sy = 1.0
            if fl & 8:
                sx = sy = struct.unpack(">h", d[p:p + 2])[0] / 16384
                p += 2
            elif fl & 0x40:
                sx, sy = (v / 16384 for v in struct.unpack(">hh", d[p:p + 4]))
                p += 4
            elif fl & 0x80:
                sx, _b, _c, sy = (v / 16384 for v in struct.unpack(">hhhh", d[p:p + 8]))
                p += 8
            if not fl & 2:
                dx = dy = 0  # matched points: rare in Latin letters, so the part stays where it is
            for c in self.outline(gi, depth + 1):
                cons.append([(x * sx + dx, y * sy + dy, on) for x, y, on in c])
            if not fl & 0x20:
                break
        return cons


_TTFS = {}


def ttf(path, face=None):
    key = (str(path), face)
    if key not in _TTFS:
        _TTFS[key] = TTF(path, face)
    return _TTFS[key]




# ---------------------------------------------------------------- the PDF

FALLBACK_FILES = ["Arial Unicode.ttf", "arialuni.ttf", "Apple Symbols.ttf", "seguisym.ttf", "Arial.ttf",
                  "arial.ttf"]
FALLBACK_NAMES = ["DejaVuSans.ttf", "NotoSans-Regular.ttf", "FreeSans.ttf"]
_FALLBACKS = None


def fallbacks():
    """Fonts to borrow a letter from when the main one hasn't got it (accents, Greek, Cyrillic, symbols)."""
    global _FALLBACKS
    if _FALLBACKS is None:
        _FALLBACKS, seen = [], set()
        for fn in FALLBACK_FILES:
            for d in FONT_DIRS:
                p = Path(d + fn)
                if p.is_file() and str(p) not in seen:
                    seen.add(str(p))
                    f = ttf(p)
                    if usable(f) and f.name not in {x.name for x in _FALLBACKS}:
                        _FALLBACKS.append(f)
                    break
        idx = _font_index()
        for fn in FALLBACK_NAMES:
            if fn.lower() in idx:
                f = ttf(idx[fn.lower()])
                if usable(f):
                    _FALLBACKS.append(f)
    return _FALLBACKS


def num(v):
    if isinstance(v, int):
        return str(v)
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "", "-") else s


SKIP_CHARS = {0x200B, 0x200C, 0x200D, 0xFE0E, 0xFE0F, 0x2060}


def runs_of(font, s):
    """Split text into (font, text) runs, borrowing letters the font hasn't got. Letters no font has
    (emoji, mostly) are left out and returned as the second value."""
    out, missing = [], []
    for ch in s:
        o = ord(ch)
        if o in SKIP_CHARS or 0x1F3FB <= o <= 0x1F3FF:
            continue
        f = font if o in font.cmap else None
        if f is None:
            if ch in "\t\n\r":
                ch, f = " ", font
            else:
                f = next((fb for fb in fallbacks() if o in fb.cmap and fb.outline(fb.cmap[o]) is not None), None)
        if f is None:
            missing.append(ch)
            continue
        if out and out[-1][0] is f:
            out[-1][1] += ch
        else:
            out.append([f, ch])
    return [(f, t) for f, t in out], missing


def measure(font, s, size, tracking=0.0):
    runs, _m = runs_of(font, s)
    w = sum(f.width(t, size) for f, t in runs)
    n = sum(len(t) for _f, t in runs)
    return w + tracking * max(0, n - 1)


def wrap_words(font, text, size, max_w, tracking=0.0):
    """Greedy word wrap. A word longer than the line is broken by letters."""
    lines = []
    for para in str(text).split("\n"):
        cur = ""
        for word in para.split():
            trial = (cur + " " + word) if cur else word
            if measure(font, trial, size, tracking) <= max_w:
                cur = trial
                continue
            if cur:
                lines.append(cur)
            cur = ""
            while measure(font, word, size, tracking) > max_w and len(word) > 1:
                k = len(word)
                while k > 1 and measure(font, word[:k] + "-", size, tracking) > max_w:
                    k -= 1
                lines.append(word[:k] + "-")
                word = word[k:]
            cur = word
        lines.append(cur)
    while len(lines) > 1 and not lines[-1]:
        lines.pop()
    return lines


def fit_lines(font, text, max_w, max_h, big, small, leading=1.18, most_lines=None, tracking=0.0):
    """The biggest size from big down to small where the text fits the box. Returns (size, lines, fits)."""
    size = big
    while True:
        lines = wrap_words(font, text, size, max_w, tracking)
        ok = len(lines) * size * leading <= max_h + 0.01 and (most_lines is None or len(lines) <= most_lines)
        ok = ok and all(measure(font, ln, size, tracking) <= max_w + 0.5 for ln in lines)
        if ok or size <= small:
            return size, lines, ok
        size = max(small, size - max(0.25, size * 0.05))


class PDF:
    """Enough of a PDF writer for a printed game: shapes, text with real fonts (each letter drawn
    from its outline, so it prints the same everywhere), pictures and see-through layers."""

    def __init__(self, dry=False):
        self.objs, self.pages, self.dry = [], [], dry
        self.fonts, self.images, self.alphas, self.forms = {}, {}, {}, {}
        self.res_num = self.reserve()
        self.problems, self.notes, self.missing = [], [], set()

    def reserve(self):
        self.objs.append(None)
        return len(self.objs)

    def put(self, n, data):
        self.objs[n - 1] = data if isinstance(data, bytes) else data.encode("latin-1")

    def add(self, data):
        n = self.reserve()
        self.put(n, data)
        return n

    def stream(self, content, head="", compress=True):
        if isinstance(content, str):
            content = content.encode("latin-1")
        if compress:
            content = zlib.compress(content, 6)
            head += " /Filter /FlateDecode"
        return b"<< /Length %d %s >>\nstream\n" % (len(content), head.encode("latin-1")) + content + b"\nendstream"

    def problem(self, msg):
        if msg not in self.problems:
            self.problems.append(msg)

    def note(self, msg):
        if msg not in self.notes:
            self.notes.append(msg)

    def page(self, w, h, label=""):
        p = Page(self, w, h, label)
        self.pages.append(p)
        return p

    def glyphs(self, font):
        key = id(font)
        if key not in self.fonts:
            self.fonts[key] = Glyphs(self, font, len(self.fonts))
        return self.fonts[key]

    def alpha(self, a):
        a = round(max(0.0, min(1.0, a)), 2)
        if a not in self.alphas:
            self.alphas[a] = f"A{round(a * 100)}"
        return self.alphas[a]

    def image(self, path):
        path = str(path)
        if path not in self.images:
            self.images[path] = load_image(self, path)
        return self.images[path]

    def form(self, key, w, h):
        """A drawing used on more than one page (the board, on every tile)."""
        f = Page(self, w, h, key)
        f.num = self.reserve()
        f.name = f"X{len(self.forms)}"
        self.forms[key] = f
        return f

    def save(self, path):
        page_nums = []
        kids = self.reserve()
        for p in self.pages:
            c = self.add(self.stream(p.content()))
            n = self.add(f"<< /Type /Page /Parent {kids} 0 R /MediaBox [0 0 {num(p.w)} {num(p.h)}] "
                         f"/Resources {self.res_num} 0 R /Contents {c} 0 R >>")
            page_nums.append(n)
        for f in self.forms.values():
            self.put(f.num, self.stream(f.content(), f"/Type /XObject /Subtype /Form /BBox [0 0 {num(f.w)} "
                                                     f"{num(f.h)}] /Resources {self.res_num} 0 R"))
        self.put(kids, f"<< /Type /Pages /Kids [{' '.join(f'{n} 0 R' for n in page_nums)}] "
                       f"/Count {len(page_nums)} >>")
        fonts = []
        for g in self.fonts.values():
            fonts += g.build()
        xo = [f"/{im['name']} {im['num']} 0 R" for im in self.images.values() if im]
        xo += [f"/{f.name} {f.num} 0 R" for f in self.forms.values()]
        gs = [f"/{nm} << /Type /ExtGState /ca {num(a)} /CA {num(a)} >>" for a, nm in self.alphas.items()]
        self.put(self.res_num, "<< /Font << " + " ".join(fonts) + " >> /XObject << " + " ".join(xo) +
                 " >> /ExtGState << " + " ".join(gs) + " >> /ProcSet [/PDF /Text /ImageB /ImageC] >>")
        cat = self.add(f"<< /Type /Catalog /Pages {kids} 0 R /ViewerPreferences << /PrintScaling /None >> >>")
        info = self.add("<< /Producer (Board Game skill " + VERSION + ") /Creator (boardgame.py) >>")
        out = bytearray(b"%PDF-1.6\n%\xe2\xe3\xcf\xd3\n")
        offs = []
        for i, o in enumerate(self.objs):
            offs.append(len(out))
            out += b"%d 0 obj\n" % (i + 1) + (o or b"null") + b"\nendobj\n"
        xref = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(self.objs) + 1)
        out += b"".join(b"%010d 00000 n \n" % o for o in offs)
        out += (b"trailer\n<< /Size %d /Root %d 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n"
                % (len(self.objs) + 1, cat, info, xref))
        path = Path(path)
        tmp = path.with_name(path.name + ".part")
        tmp.write_bytes(bytes(out))
        os.replace(tmp, path)
        return len(out)


class Glyphs:
    """One font's letters, as Type 3 fonts of up to 255 letters each, made when the PDF is saved."""

    def __init__(self, pdf, font, key):
        self.pdf, self.font, self.key = pdf, font, key
        self.slots, self.where, self.uni = [], {}, {}

    def code(self, gid, ch):
        if gid not in self.where:
            if not self.slots or len(self.slots[-1][2]) >= 255:
                self.slots.append((self.pdf.reserve(), f"F{self.key}s{len(self.slots)}", []))
            s = self.slots[-1]
            s[2].append(gid)
            self.where[gid] = (len(self.slots) - 1, len(s[2]))
            self.uni[gid] = ch
        return self.where[gid]

    def build(self):
        f, pdf, out = self.font, self.pdf, []
        for n, name, gids in self.slots:
            procs, widths = [], []
            for code, gid in enumerate(gids, 1):
                cons = f.outline(gid)
                adv = f.advance(gid)
                xs = [p[0] for c in cons for p in c] or [0]
                ys = [p[1] for c in cons for p in c] or [0]
                body = f"{adv} 0 {num(min(xs))} {num(min(ys))} {num(max(xs))} {num(max(ys))} d1\n"
                ops = tt_path(cons)
                if ops:
                    body += "\n".join(ops) + "\nf\n"
                procs.append(f"/g{code} {pdf.add(pdf.stream(body))} 0 R")
                widths.append(str(adv))
            tu = pdf.add(pdf.stream(to_unicode([self.uni[g] for g in gids])))
            s = 1 / f.upm
            pdf.put(n, f"<< /Type /Font /Subtype /Type3 /FontBBox [0 0 0 0] /FontMatrix [{s:.8f} 0 0 {s:.8f} 0 0] "
                       f"/CharProcs << {' '.join(procs)} >> /Encoding << /Type /Encoding /Differences [1 "
                       f"{' '.join(f'/g{i}' for i in range(1, len(gids) + 1))}] >> /FirstChar 1 "
                       f"/LastChar {len(gids)} /Widths [{' '.join(widths)}] /ToUnicode {tu} 0 R "
                       f"/Resources << >> >>")
            out.append(f"/{name} {n} 0 R")
        return out


def tt_path(contours):
    """TrueType outlines (quadratic) as PDF path operators (cubic)."""
    ops = []
    for c in contours:
        if len(c) < 2:
            continue
        pts, n = [], len(c)
        for i in range(n):
            x, y, on = c[i]
            pts.append((x, y, on))
            nx, ny, non = c[(i + 1) % n]
            if not on and not non:
                pts.append(((x + nx) / 2, (y + ny) / 2, True))
        k = next((i for i, p in enumerate(pts) if p[2]), None)
        if k is None:
            continue
        pts = pts[k:] + pts[:k]
        m = len(pts)
        cx, cy = pts[0][0], pts[0][1]
        ops.append(f"{num(cx)} {num(cy)} m")
        i = 1
        while i <= m:
            x, y, on = pts[i % m]
            if on:
                if i < m:
                    ops.append(f"{num(x)} {num(y)} l")
                cx, cy = x, y
                i += 1
            else:
                ex, ey, _o = pts[(i + 1) % m]
                ops.append(f"{num(cx + 2 / 3 * (x - cx))} {num(cy + 2 / 3 * (y - cy))} "
                           f"{num(ex + 2 / 3 * (x - ex))} {num(ey + 2 / 3 * (y - ey))} {num(ex)} {num(ey)} c")
                cx, cy = ex, ey
                i += 2
        ops.append("h")
    return ops


def to_unicode(chars):
    def hexu(ch):
        b = ch.encode("utf-16-be")
        return b.hex().upper()
    lines = ["/CIDInit /ProcSet findresource begin", "12 dict begin", "begincmap",
             "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
             "/CMapName /Adobe-Identity-UCS def", "/CMapType 2 def",
             "1 begincodespacerange", "<00> <FF>", "endcodespacerange"]
    items = [f"<{i:02X}> <{hexu(ch)}>" for i, ch in enumerate(chars, 1)]
    for k in range(0, len(items), 100):
        part = items[k:k + 100]
        lines += [f"{len(part)} beginbfchar"] + part + ["endbfchar"]
    lines += ["endcmap", "CMapName currentdict /CMap defineresource pop", "end", "end"]
    return "\n".join(lines)


# ---------------------------------------------------------------- pictures

def jpeg_info(d):
    """(width, height, colour channels, EXIF orientation) of a JPEG, or None."""
    if d[:2] != b"\xff\xd8":
        return None
    i, orient = 2, 1
    while i + 4 <= len(d):
        if d[i] != 0xFF:
            i += 1
            continue
        mk = d[i + 1]
        if mk == 0xFF:
            i += 1
            continue
        if mk in (0xD8, 0x01) or 0xD0 <= mk <= 0xD7:
            i += 2
            continue
        ln = struct.unpack(">H", d[i + 2:i + 4])[0]
        if mk == 0xE1 and d[i + 4:i + 10] == b"Exif\0\0":
            orient = exif_orientation(d[i + 10:i + 2 + ln]) or 1
        if mk in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", d[i + 5:i + 9])
            return w, h, d[i + 9], orient
        i += 2 + ln
    return None


def exif_orientation(t):
    try:
        e = "<" if t[:2] == b"II" else ">"
        off = struct.unpack(e + "I", t[4:8])[0]
        n = struct.unpack(e + "H", t[off:off + 2])[0]
        for k in range(n):
            p = off + 2 + 12 * k
            tag, _typ, _cnt = struct.unpack(e + "HHI", t[p:p + 8])
            if tag == 0x0112:
                return struct.unpack(e + "H", t[p + 8:p + 10])[0]
    except (struct.error, IndexError):
        pass
    return 1


def png_chunks(d):
    i, out = 8, []
    while i + 8 <= len(d):
        ln = struct.unpack(">I", d[i:i + 4])[0]
        out.append((d[i + 4:i + 8], d[i + 8:i + 8 + ln]))
        i += 12 + ln
    return out


def png_pixels(d):
    """A PNG decoded to (width, height, RGB bytes), see-through parts on white. Plain Python, so slow for
    big pictures: they're made smaller first."""
    ch = png_chunks(d)
    ihdr = next(c for t, c in ch if t == b"IHDR")
    w, h, depth, ctype, _c, _f, inter = struct.unpack(">IIBBBBB", ihdr)
    if inter:
        raise ValueError("interlaced")
    pal = next((c for t, c in ch if t == b"PLTE"), b"")
    trns = next((c for t, c in ch if t == b"tRNS"), b"")
    raw = zlib.decompress(b"".join(c for t, c in ch if t == b"IDAT"))
    chans = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    bpp_bits = chans * depth
    stride = (w * bpp_bits + 7) // 8
    bpp = max(1, bpp_bits // 8)
    prev = bytearray(stride)
    out = bytearray()
    p = 0
    for _y in range(h):
        ft = raw[p]
        line = bytearray(raw[p + 1:p + 1 + stride])
        p += 1 + stride
        if ft == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ft == 3:
            for i in range(stride):
                line[i] = (line[i] + ((line[i - bpp] if i >= bpp else 0) + prev[i]) // 2) & 255
        elif ft == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        prev = line
        if depth == 16:
            line = line[0::2]
        elif depth < 8:
            vals, per = [], 8 // depth
            mask = (1 << depth) - 1
            for byte in line:
                for k in range(per):
                    vals.append((byte >> (8 - depth * (k + 1))) & mask)
            line = bytearray(vals[:w])
            if ctype == 0:
                line = bytearray(v * 255 // mask for v in line)
        for x in range(w):
            if ctype == 0:
                g = line[x]
                out += bytes((g, g, g))
            elif ctype == 2:
                out += line[3 * x:3 * x + 3]
            elif ctype == 3:
                k = line[x]
                r, g, b = pal[3 * k:3 * k + 3] or b"\0\0\0"
                a = trns[k] if k < len(trns) else 255
                out += bytes((255 - (255 - r) * a // 255, 255 - (255 - g) * a // 255, 255 - (255 - b) * a // 255))
            elif ctype == 4:
                g, a = line[2 * x], line[2 * x + 1]
                v = 255 - (255 - g) * a // 255
                out += bytes((v, v, v))
            else:
                r, g, b, a = line[4 * x:4 * x + 4]
                out += bytes((255 - (255 - r) * a // 255, 255 - (255 - g) * a // 255, 255 - (255 - b) * a // 255))
    return w, h, bytes(out)


def load_image(pdf, path):
    """A picture as a PDF image: JPEGs go in as they are, PNGs are unpacked."""
    try:
        d = Path(path).read_bytes()
    except OSError:
        pdf.problem(f"The picture {path} is gone. Add it again, or take it out of game.json.")
        return None
    name = f"I{len(pdf.images)}"
    info = jpeg_info(d)
    if info:
        w, h, nc, orient = info
        if nc not in (1, 3):
            pdf.problem(f"{Path(path).name} is a CMYK JPEG, which prints oddly. Save it again as a normal JPG "
                        "(any photo app's Export does it).")
            return None
        if cut_short(d):
            pdf.problem(f"{Path(path).name} stops part of the way through (a download that didn't finish?). "
                        "Save it again.")
            return None
        n = pdf.add(pdf.stream(d, f"/Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace "
                                  f"/{'DeviceGray' if nc == 1 else 'DeviceRGB'} /BitsPerComponent 8 "
                                  f"/Filter /DCTDecode", compress=False))
        return {"num": n, "name": name, "w": w, "h": h, "orient": orient}
    if d[:8] == b"\x89PNG\r\n\x1a\n":
        try:
            ihdr = png_chunks(d)[0][1]
            w, h, depth, ctype, _c, _f, inter = struct.unpack(">IIBBBBB", ihdr)
            if depth == 8 and ctype in (0, 2) and not inter:
                data = b"".join(c for t, c in png_chunks(d) if t == b"IDAT")
                cols = 1 if ctype == 0 else 3
                n = pdf.add(pdf.stream(data, f"/Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace "
                                             f"/{'DeviceGray' if cols == 1 else 'DeviceRGB'} /BitsPerComponent 8 "
                                             f"/Filter /FlateDecode /DecodeParms << /Predictor 15 /Colors {cols} "
                                             f"/BitsPerComponent 8 /Columns {w} >>", compress=False))
                return {"num": n, "name": name, "w": w, "h": h, "orient": 1}
            w, h, rgb = png_pixels(d)
            n = pdf.add(pdf.stream(rgb, f"/Type /XObject /Subtype /Image /Width {w} /Height {h} "
                                        f"/ColorSpace /DeviceRGB /BitsPerComponent 8"))
            return {"num": n, "name": name, "w": w, "h": h, "orient": 1}
        except (ValueError, zlib.error, struct.error, StopIteration, IndexError, KeyError):
            pdf.problem(f"{Path(path).name} is a PNG this tool can't read. Add it again with the art or "
                        "photo command, which turns it into a JPG.")
            return None
    pdf.problem(f"{Path(path).name} isn't a JPG or a PNG. Add it with the art or photo command, which "
                "turns it into one.")
    return None


def cut_short(d):
    if d[:2] == b"\xff\xd8":
        return d.rfind(b"\xff\xd9") < d.rfind(b"\xff\xda")
    if d[:8] == b"\x89PNG\r\n\x1a\n":
        return b"IEND" not in d[-64:]
    return False


# ---------------------------------------------------------------- drawing on a page

class Page:
    """A page (or a drawing used on several pages). Points, from the top left corner."""

    def __init__(self, pdf, w, h, label=""):
        self.pdf, self.w, self.h, self.label, self.ops = pdf, w, h, label, []

    def content(self):
        return "\n".join(self.ops) + "\n"

    def Y(self, y):
        return self.h - y

    def _col(self, rgb, stroke=False):
        r, g, b = (max(0.0, min(1.0, v)) for v in rgb)
        return f"{num(r)} {num(g)} {num(b)} {'RG' if stroke else 'rg'}"

    def _paint(self, fill, stroke, lw, dash=None, evenodd=False, cap=None, join=None):
        pre = []
        if fill is not None:
            pre.append(self._col(fill))
        if stroke is not None:
            pre.append(self._col(stroke, True))
            pre.append(f"{num(lw)} w")
            pre.append(f"[{' '.join(num(v) for v in dash)}] 0 d" if dash else "[] 0 d")
            if cap is not None:
                pre.append(f"{cap} J")
            if join is not None:
                pre.append(f"{join} j")
        if fill is not None and stroke is not None:
            op = "B*" if evenodd else "B"
        elif fill is not None:
            op = "f*" if evenodd else "f"
        elif stroke is not None:
            op = "S"
        else:
            op = "n"
        return pre, op

    def save(self):
        self.ops.append("q")

    def restore(self):
        self.ops.append("Q")

    def alpha(self, a):
        self.ops.append(f"/{self.pdf.alpha(a)} gs")

    def rotate(self, deg, cx, cy):
        """Turn what's drawn next round a point (between save and restore)."""
        a = math.radians(deg)
        c, s = math.cos(a), math.sin(a)
        px, py = cx, self.Y(cy)
        self.ops.append(f"{num(c)} {num(s)} {num(-s)} {num(c)} {num(px - c * px + s * py)} "
                        f"{num(py - s * px - c * py)} cm")

    def shift(self, dx, dy, scale=1.0, content_h=None):
        """Move (and scale) what's drawn next, so its top left corner lands at dx, dy. content_h is
        the height of what's drawn, when it's a drawing of its own (a form)."""
        ch = self.h if content_h is None else content_h
        self.ops.append(f"{num(scale)} 0 0 {num(scale)} {num(dx)} {num(self.h - dy - scale * ch)} cm")

    def path_ops(self, cmds):
        out = []
        for c in cmds:
            if c[0] == "M":
                out.append(f"{num(c[1])} {num(self.Y(c[2]))} m")
            elif c[0] == "L":
                out.append(f"{num(c[1])} {num(self.Y(c[2]))} l")
            elif c[0] == "C":
                out.append(f"{num(c[1])} {num(self.Y(c[2]))} {num(c[3])} {num(self.Y(c[4]))} "
                           f"{num(c[5])} {num(self.Y(c[6]))} c")
            else:
                out.append("h")
        return out

    def path(self, cmds, fill=None, stroke=None, lw=1.0, dash=None, evenodd=False, cap=None, join=None):
        if not cmds:
            return
        pre, op = self._paint(fill, stroke, lw, dash, evenodd, cap, join)
        self.ops += pre + self.path_ops(cmds) + [op]

    def clip(self, cmds, evenodd=False):
        self.ops += self.path_ops(cmds) + ["W* n" if evenodd else "W n"]

    def rect(self, x, y, w, h, fill=None, stroke=None, lw=1.0, r=0.0, dash=None):
        self.path(rrect(x, y, w, h, r), fill, stroke, lw, dash, join=1)

    def circle(self, cx, cy, r, fill=None, stroke=None, lw=1.0, dash=None):
        self.path(circle_path(cx, cy, r), fill, stroke, lw, dash)

    def line(self, x1, y1, x2, y2, colour, lw=1.0, dash=None, cap=1):
        self.path([("M", x1, y1), ("L", x2, y2)], None, colour, lw, dash, cap=cap)

    def poly(self, pts, fill=None, stroke=None, lw=1.0, closed=True, dash=None, join=1):
        cmds = [("M",) + tuple(pts[0])] + [("L",) + tuple(p) for p in pts[1:]]
        if closed:
            cmds.append(("Z",))
        self.path(cmds, fill, stroke, lw, dash, join=join, cap=1)

    def text(self, s, x, y, font, size, colour, align="left", tracking=0.0):
        """Words with their baseline at y. Returns how wide they were."""
        s = str(s)
        runs, missing = runs_of(font, s)
        for ch in missing:
            self.pdf.missing.add(ch)
        w = measure(font, s, size, tracking)
        if align == "center":
            x -= w / 2
        elif align == "right":
            x -= w
        if not runs:
            return w
        out = ["BT", self._col(colour), f"{num(tracking)} Tc", f"1 0 0 1 {num(x)} {num(self.Y(y))} Tm"]
        for f, t in runs:
            g = self.pdf.glyphs(f)
            cur, buf = None, ""
            for ch in t:
                gid = f.cmap.get(ord(ch), 0)
                slot, code = g.code(gid, ch)
                if slot != cur:
                    if buf:
                        out.append(f"<{buf}> Tj")
                    out.append(f"/{g.slots[slot][1]} {num(size)} Tf")
                    cur, buf = slot, ""
                buf += f"{code:02X}"
            if buf:
                out.append(f"<{buf}> Tj")
        out.append("ET")
        self.ops += out
        return w

    def lines(self, lines, x, y, font, size, colour, align="left", leading=1.18, tracking=0.0):
        """Lines from the top at y (the first line's top, not its baseline). Returns the bottom."""
        base = y + size * 0.86
        for ln in lines:
            self.text(ln, x, base, font, size, colour, align, tracking)
            base += size * leading
        return y + len(lines) * size * leading

    def box_text(self, text, x, y, w, h, font, big, small, colour, align="center", valign="middle",
                 leading=1.18, what=None, most_lines=None, tracking=0.0):
        """Text fitted into a box: as big as it fits. If it can't fit at the smallest size, it says so."""
        size, lines, ok = fit_lines(font, text, w, h, big, small, leading, most_lines, tracking)
        if not ok and what:
            self.pdf.problem(what)
        th = len(lines) * size * leading
        top = y if valign == "top" else y + h - th if valign == "bottom" else y + (h - th) / 2
        ax = x + w / 2 if align == "center" else x + w if align == "right" else x
        self.lines(lines, ax, top, font, size, colour, align, leading, tracking)
        return size, lines, ok

    def image(self, path, x, y, w, h, fit="cover", round_r=0.0, circle=False):
        im = self.pdf.image(path)
        if not im:
            return False
        o = im["orient"]
        iw, ih = (im["h"], im["w"]) if o in (5, 6, 7, 8) else (im["w"], im["h"])
        s = max(w / iw, h / ih) if fit == "cover" else min(w / iw, h / ih)
        dw, dh = iw * s, ih * s
        dx, dy = x + (w - dw) / 2, y + (h - dh) / 2
        self.save()
        if circle:
            self.clip(circle_path(x + w / 2, y + h / 2, min(w, h) / 2))
        else:
            self.clip(rrect(x, y, w, h, round_r))
        px, py = dx, self.Y(dy + dh)
        m = {1: (dw, 0, 0, dh, px, py), 2: (-dw, 0, 0, dh, px + dw, py), 3: (-dw, 0, 0, -dh, px + dw, py + dh),
             4: (dw, 0, 0, -dh, px, py + dh), 6: (0, -dh, dw, 0, px, py + dh), 5: (0, dh, -dw, 0, px + dw, py),
             8: (0, dh, -dw, 0, px + dw, py), 7: (0, -dh, dw, 0, px, py + dh)}.get(o, (dw, 0, 0, dh, px, py))
        self.ops.append(" ".join(num(v) for v in m) + f" cm /{im['name']} Do")
        self.restore()
        return True

    def use_form(self, form):
        self.ops.append(f"/{form.name} Do")


K = 0.5522847498


def circle_path(cx, cy, r, ccw=False):
    return ellipse_path(cx, cy, r, r, ccw)


def ellipse_path(cx, cy, rx, ry, ccw=False):
    kx, ky = rx * K, ry * K
    p = [("M", cx + rx, cy), ("C", cx + rx, cy + ky, cx + kx, cy + ry, cx, cy + ry),
         ("C", cx - kx, cy + ry, cx - rx, cy + ky, cx - rx, cy),
         ("C", cx - rx, cy - ky, cx - kx, cy - ry, cx, cy - ry),
         ("C", cx + kx, cy - ry, cx + rx, cy - ky, cx + rx, cy), ("Z",)]
    return reverse_path(p) if ccw else p


def rrect(x, y, w, h, r=0.0, ccw=False):
    r = max(0.0, min(r, w / 2, h / 2))
    if r <= 0:
        p = [("M", x, y), ("L", x + w, y), ("L", x + w, y + h), ("L", x, y + h), ("Z",)]
    else:
        k = r * (1 - K)
        p = [("M", x + r, y), ("L", x + w - r, y), ("C", x + w - k, y, x + w, y + k, x + w, y + r),
             ("L", x + w, y + h - r), ("C", x + w, y + h - k, x + w - k, y + h, x + w - r, y + h),
             ("L", x + r, y + h), ("C", x + k, y + h, x, y + h - k, x, y + h - r),
             ("L", x, y + r), ("C", x, y + k, x + k, y, x + r, y), ("Z",)]
    return reverse_path(p) if ccw else p


def reverse_path(cmds):
    """The same closed shape drawn the other way round (for holes)."""
    segs, start, cur = [], None, None
    for c in cmds:
        if c[0] == "M":
            start = cur = (c[1], c[2])
        elif c[0] == "L":
            segs.append(("L", cur, (c[1], c[2])))
            cur = (c[1], c[2])
        elif c[0] == "C":
            segs.append(("C", cur, (c[1], c[2]), (c[3], c[4]), (c[5], c[6])))
            cur = (c[5], c[6])
    if start is None:
        return cmds
    out = [("M",) + cur]
    for s in reversed(segs):
        if s[0] == "L":
            out.append(("L",) + s[1])
        else:
            out.append(("C",) + s[3] + s[2] + s[1])
    out.append(("Z",))
    return out


def poly_path(pts, ccw=None):
    """A closed polygon; ccw=True or False forces the way round it goes (for holes)."""
    if ccw is not None:
        a = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                for i in range(len(pts)))
        if (a < 0) != ccw:
            pts = list(reversed(pts))
    return [("M",) + tuple(pts[0])] + [("L",) + tuple(p) for p in pts[1:]] + [("Z",)]


# ---------------------------------------------------------------- pictures of the pages

JXA = r"""
ObjC.import('PDFKit'); ObjC.import('AppKit');
function run(argv) {
  var src = argv[0], out = argv[1], mode = argv[2], width = parseFloat(argv[3]);
  var pages = argv[4] ? argv[4].split(',').map(function (x) { return parseInt(x, 10); }) : null;
  var doc = $.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(src));
  if (!doc || doc.isNil()) { return 'ERR cannot open'; }
  var n = doc.pageCount, list = [];
  for (var i = 0; i < n; i++) { if (!pages || pages.indexOf(i + 1) >= 0) list.push(i); }
  function png(rep, path) {
    var d = rep.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $({}));
    d.writeToFileAtomically(path, true);
  }
  function canvas(w, h) {
    var rep = $.NSBitmapImageRep.alloc.initWithBitmapDataPlanesPixelsWidePixelsHighBitsPerSampleSamplesPerPixelHasAlphaIsPlanarColorSpaceNameBytesPerRowBitsPerPixel(
      null, Math.round(w), Math.round(h), 8, 4, true, false, $.NSCalibratedRGBColorSpace, 0, 0);
    return rep;
  }
  function draw(rep, fn) {
    var ctx = $.NSGraphicsContext.graphicsContextWithBitmapImageRep(rep);
    $.NSGraphicsContext.saveGraphicsState;
    $.NSGraphicsContext.setCurrentContext(ctx);
    fn(ctx);
    ctx.flushGraphics;
    $.NSGraphicsContext.restoreGraphicsState;
  }
  function pageImage(p, w) {
    var b = p.boundsForBox($.kPDFDisplayBoxMediaBox);
    var h = w * b.size.height / b.size.width;
    return [p.thumbnailOfSizeForBox($.NSMakeSize(w, h), $.kPDFDisplayBoxMediaBox), w, h];
  }
  if (mode === 'pages') {
    var made = [];
    list.forEach(function (i) {
      var t = pageImage(doc.pageAtIndex(i), width);
      var rep = canvas(t[1], t[2]);
      draw(rep, function () {
        $.NSColor.whiteColor.setFill; $.NSRectFill($.NSMakeRect(0, 0, t[1], t[2]));
        t[0].drawInRectFromRectOperationFraction($.NSMakeRect(0, 0, t[1], t[2]), $.NSZeroRect, $.NSCompositingOperationSourceOver, 1.0);
      });
      var path = out + '/page-' + ('00' + (i + 1)).slice(-3) + '.png';
      png(rep, path); made.push(path);
    });
    return 'OK ' + made.length;
  }
  var cols = Math.min(parseInt(argv[5] || '6', 10), list.length), gap = 14, lab = 18;
  var thumbs = list.map(function (i) { return pageImage(doc.pageAtIndex(i), width); });
  var cellH = 0; thumbs.forEach(function (t) { cellH = Math.max(cellH, t[2]); });
  var rows = Math.ceil(list.length / cols);
  var W = cols * width + (cols + 1) * gap, H = rows * (cellH + lab) + (rows + 1) * gap;
  var rep = canvas(W, H);
  draw(rep, function () {
    $.NSColor.colorWithCalibratedRedGreenBlueAlpha(0.88, 0.88, 0.9, 1).setFill; $.NSRectFill($.NSMakeRect(0, 0, W, H));
    var attrs = $.NSDictionary.dictionaryWithObjectsForKeys(
      $([$.NSFont.boldSystemFontOfSize(12), $.NSColor.blackColor]),
      $([$.NSFontAttributeName, $.NSForegroundColorAttributeName]));
    thumbs.forEach(function (t, k) {
      var c = k % cols, r = Math.floor(k / cols);
      var x = gap + c * (width + gap), y = H - (gap + r * (cellH + lab + gap)) - lab - t[2];
      $.NSColor.whiteColor.setFill; $.NSRectFill($.NSMakeRect(x, y, t[1], t[2]));
      t[0].drawInRectFromRectOperationFraction($.NSMakeRect(x, y, t[1], t[2]), $.NSZeroRect, $.NSCompositingOperationSourceOver, 1.0);
      $(String(list[k] + 1)).drawAtPointWithAttributes($.NSMakePoint(x, y + t[2] + 3), attrs);
    });
  });
  png(rep, out);
  return 'OK sheet';
}
"""


def preview_tool():
    if sys.platform == "darwin" and shutil.which("osascript"):
        return "mac"
    if shutil.which("pdftoppm"):
        return "pdftoppm"
    return None


def render_pages(pdf_path, out_dir, width=900, pages=None):
    """Pictures of a PDF's pages, to look at. Returns the files, or [] when this computer can't."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("page-*.png"):
        old.unlink()
    tool = preview_tool()
    if tool == "mac":
        js = out_dir / ".render.js"
        js.write_text(JXA, encoding="utf-8")
        try:
            r = subprocess.run(["osascript", "-l", "JavaScript", str(js), str(pdf_path), str(out_dir), "pages",
                                str(width), ",".join(str(p) for p in pages or [])],
                               capture_output=True, text=True, timeout=300)
        except (OSError, subprocess.SubprocessError):
            return []
        finally:
            js.unlink(missing_ok=True)
        if not r.stdout.startswith("OK"):
            return []
    elif tool == "pdftoppm":
        dpi = max(30, int(width / 8.5))
        for want in pages or [None]:
            args = ["pdftoppm", "-png", "-r", str(dpi)]
            if want:
                args += ["-f", str(want), "-l", str(want)]
            try:
                subprocess.run(args + [str(pdf_path), str(out_dir / "page")], capture_output=True, timeout=300)
            except (OSError, subprocess.SubprocessError):
                return []
            for f in out_dir.glob("page-*.png"):
                m = re.search(r"page-0*(\d+)\.png$", f.name)
                if m and f.name != f"page-{int(m.group(1)):03d}.png":
                    f.rename(out_dir / f"page-{int(m.group(1)):03d}.png")
    else:
        return []
    return sorted(out_dir.glob("page-*.png"))


def contact_sheet(pdf_path, out_png, width=260, cols=6, pages=None):
    """Every page small, on one picture (on a Mac)."""
    if preview_tool() != "mac":
        return False
    js = Path(out_png).with_name(".sheet.js")
    js.write_text(JXA, encoding="utf-8")
    try:
        r = subprocess.run(["osascript", "-l", "JavaScript", str(js), str(pdf_path), str(out_png), "sheet",
                            str(width), ",".join(str(p) for p in pages or []), str(cols)],
                           capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.SubprocessError):
        return False
    finally:
        js.unlink(missing_ok=True)
    return r.stdout.startswith("OK")



# ---------------------------------------------------------------- icons, drawn from shapes

def _area(cmds):
    # the control points too: a shape made of two curves between the same two points (a smile) has
    # no area from its end points alone
    pts = []
    for c in cmds:
        if c[0] in "ML":
            pts.append((c[1], c[2]))
        elif c[0] == "C":
            pts += [(c[1], c[2]), (c[3], c[4]), (c[5], c[6])]
    return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
               for i in range(len(pts)))


def solid(cmds):
    return cmds if _area(cmds) >= 0 else reverse_path(cmds)


def hole(cmds):
    return cmds if _area(cmds) < 0 else reverse_path(cmds)


def Cs(cx, cy, r, h=False):
    return circle_path(cx, cy, r, h)


def Es(cx, cy, rx, ry, h=False):
    return ellipse_path(cx, cy, rx, ry, h)


def Rs(x, y, w, h, r=0.0, hl=False):
    return rrect(x, y, w, h, r, hl)


def Ps(pts, h=False):
    return poly_path(pts, ccw=h)


def star_pts(cx, cy, ro, ri, n=5, rot=-90):
    return [(cx + (ro if k % 2 == 0 else ri) * math.cos(math.radians(rot + 180 * k / n)),
             cy + (ro if k % 2 == 0 else ri) * math.sin(math.radians(rot + 180 * k / n))) for k in range(2 * n)]


def Bz(*pts):
    """A closed curve: a start point, then (c1, c2, end) triples as 6 numbers each, or 2 for a line."""
    cmds = [("M", pts[0], pts[1])]
    i = 2
    rest = pts[2:]
    while rest:
        if rest[0] == "L":
            cmds.append(("L", rest[1], rest[2]))
            rest = rest[3:]
        else:
            cmds.append(("C",) + tuple(rest[:6]))
            rest = rest[6:]
    cmds.append(("Z",))
    return cmds


def rot_cmds(cmds, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    out = []
    for cm in cmds:
        if cm[0] == "Z":
            out.append(cm)
            continue
        v = list(cm[1:])
        for i in range(0, len(v), 2):
            x, y = v[i], v[i + 1]
            v[i], v[i + 1] = x * c - y * s, x * s + y * c
        out.append((cm[0],) + tuple(v))
    return out


def crescent():
    R1, (cx2, cy2, R2) = 0.92, (0.42, -0.3, 0.74)
    pts = []
    inside2 = lambda x, y: (x - cx2) ** 2 + (y - cy2) ** 2 < R2 ** 2
    for k in range(180):
        a = 2 * math.pi * k / 180
        x, y = R1 * math.cos(a), R1 * math.sin(a)
        if not inside2(x, y):
            pts.append((a, x, y))
    # the outer edge runs from the last point outside circle 2 round to the first; then back along circle 2
    angs = [p[0] for p in pts]
    gaps = [(angs[(i + 1) % len(angs)] - angs[i]) % (2 * math.pi) for i in range(len(angs))]
    j = gaps.index(max(gaps))
    order = pts[j + 1:] + pts[:j + 1]
    outer = [(x, y) for _a, x, y in order]
    (x0, y0), (x1, y1) = outer[-1], outer[0]
    a0, a1 = math.atan2(y0 - cy2, x0 - cx2), math.atan2(y1 - cy2, x1 - cx2)
    if a1 < a0:
        a1 += 2 * math.pi
    inner = []
    for k in range(1, 60):
        a = a0 + (a1 - a0) * k / 60
        x, y = cx2 + R2 * math.cos(a), cy2 + R2 * math.sin(a)
        if x * x + y * y <= R1 * R1 + 1e-9:
            inner.append((x, y))
    if len(inner) < 3:
        inner = []
        for k in range(1, 60):
            a = a0 - (2 * math.pi - (a1 - a0)) * k / 60
            x, y = cx2 + R2 * math.cos(a), cy2 + R2 * math.sin(a)
            if x * x + y * y <= R1 * R1 + 1e-9:
                inner.append((x, y))
    return Ps(outer + inner)


ICONS = {
    "star": lambda: [Ps(star_pts(0, 0.06, 1, 0.42))],
    "heart": lambda: [solid(Bz(0, 0.92, -0.1, 0.8, -1, 0.2, -1, -0.33, -1, -0.8, -0.42, -1, 0, -0.55,
                              0.42, -1, 1, -0.8, 1, -0.33, 1, 0.2, 0.1, 0.8, 0, 0.92))],
    "flag": lambda: [Rs(-0.78, -0.95, 0.16, 1.9, 0.06), Ps([(-0.62, -0.9), (0.9, -0.62), (0.32, -0.33),
                                                           (0.9, -0.04), (-0.62, 0.2)])],
    "crown": lambda: [Ps([(-0.95, -0.4), (-0.48, 0.05), (0, -0.72), (0.48, 0.05), (0.95, -0.4), (0.76, 0.5),
                          (-0.76, 0.5)]), Rs(-0.76, 0.58, 1.52, 0.27, 0.06), Cs(-0.95, -0.48, 0.13),
                      Cs(0, -0.8, 0.13), Cs(0.95, -0.48, 0.13)],
    "coin": lambda: [Cs(0, 0, 1), Cs(0, 0, 0.8, True), Cs(0, 0, 0.66), Ps(star_pts(0, 0.03, 0.44, 0.19), True)],
    "lightning": lambda: [Ps([(0.18, -1), (-0.68, 0.14), (-0.06, 0.14), (-0.3, 1), (0.68, -0.22),
                              (0.06, -0.22), (0.34, -1)])],
    "skull": lambda: [Cs(0, -0.2, 0.8), Rs(-0.45, 0.35, 0.9, 0.58, 0.14), Cs(-0.3, -0.12, 0.21, True),
                      Cs(0.3, -0.12, 0.21, True), Ps([(0, 0.13), (-0.11, 0.31), (0.11, 0.31)], True),
                      Rs(-0.2, 0.68, 0.09, 0.25, 0, True), Rs(0.11, 0.68, 0.09, 0.25, 0, True)],
    "arrow": lambda: [Ps([(-0.92, -0.27), (0.18, -0.27), (0.18, -0.72), (0.96, 0), (0.18, 0.72),
                          (0.18, 0.27), (-0.92, 0.27)])],
    "shield": lambda: [solid(Bz(-0.84, -0.66, "L", 0, -1, "L", 0.84, -0.66, 0.84, 0.3, 0.42, 0.76, 0, 1,
                                -0.42, 0.76, -0.84, 0.3, -0.84, -0.66))],
    "sun": lambda: [Cs(0, 0, 0.5)] + [Ps([(0.62 * math.cos(a - 0.2), 0.62 * math.sin(a - 0.2)),
                                          (math.cos(a), math.sin(a)),
                                          (0.62 * math.cos(a + 0.2), 0.62 * math.sin(a + 0.2))])
                                      for a in [k * math.pi / 4 for k in range(8)]],
    "moon": lambda: [crescent()],
    "flame": lambda: [solid(Bz(0, -1, 0.15, -0.55, 0.8, -0.35, 0.76, 0.25, 0.72, 0.72, 0.4, 0.98, 0, 0.98,
                               -0.45, 0.98, -0.78, 0.68, -0.76, 0.25, -0.73, -0.12, -0.42, -0.26, -0.36, -0.62,
                               -0.16, -0.42, -0.1, -0.26, -0.04, -0.2, 0.06, -0.5, 0.01, -0.8, 0, -1)),
                      hole(Bz(0.02, 0.06, 0.12, 0.22, 0.4, 0.38, 0.38, 0.62, 0.36, 0.84, 0.18, 0.9, 0.02, 0.9,
                              -0.18, 0.9, -0.36, 0.8, -0.35, 0.6, -0.33, 0.4, -0.12, 0.28, 0.02, 0.06))],
    "drop": lambda: [solid(Bz(0, -1, 0.25, -0.55, 0.75, -0.05, 0.75, 0.35, 0.75, 0.76, 0.4, 1, 0, 1,
                              -0.4, 1, -0.75, 0.76, -0.75, 0.35, -0.75, -0.05, -0.25, -0.55, 0, -1))],
    "leaf": lambda: [solid(Bz(-0.82, 0.82, -0.92, -0.22, -0.22, -0.92, 0.92, -0.92, 0.92, 0.22, 0.22, 0.92,
                              -0.82, 0.82)), Ps([(-0.62, 0.66), (-0.66, 0.62), (0.6, -0.64), (0.64, -0.6)], True)],
    "tree": lambda: [Rs(-0.13, 0.42, 0.26, 0.55), Ps([(0, -1), (0.62, -0.22), (-0.62, -0.22)]),
                     Ps([(0, -0.62), (0.82, 0.5), (-0.82, 0.5)])],
    "house": lambda: [Ps([(0, -0.96), (0.96, -0.08), (0.72, -0.08), (0.72, 0.92), (-0.72, 0.92), (-0.72, -0.08),
                          (-0.96, -0.08)]), Rs(-0.17, 0.36, 0.34, 0.56, 0.05, True)],
    "key": lambda: [Cs(-0.46, 0, 0.46), Cs(-0.46, 0, 0.21, True), Rs(-0.06, -0.11, 1.0, 0.22),
                    Rs(0.6, 0.1, 0.13, 0.3), Rs(0.8, 0.1, 0.13, 0.22)],
    "gem": lambda: [Ps([(-0.55, -0.72), (0.55, -0.72), (1, -0.22), (0, 0.95), (-1, -0.22)]),
                    Ps([(-0.32, -0.22), (0.32, -0.22), (0, 0.5)], True)],
    "trophy": lambda: [Ps([(-0.62, -0.92), (0.62, -0.92), (0.52, -0.12), (0.16, 0.22), (-0.16, 0.22),
                           (-0.52, -0.12)]), Cs(-0.64, -0.5, 0.3), Cs(-0.64, -0.5, 0.16, True),
                       Cs(0.64, -0.5, 0.3), Cs(0.64, -0.5, 0.16, True), Rs(-0.11, 0.18, 0.22, 0.44),
                       Rs(-0.52, 0.6, 1.04, 0.32, 0.08)],
    "clock": lambda: [Cs(0, 0, 1), Cs(0, 0, 0.82, True), Rs(-0.07, -0.64, 0.14, 0.7, 0.06),
                      Rs(-0.07, -0.07, 0.52, 0.14, 0.06), Cs(0, 0, 0.12)],
    "bell": lambda: [solid(Bz(0, -0.84, 0.46, -0.84, 0.62, -0.45, 0.62, 0, "L", 0.62, 0.36, "L", 0.86, 0.6,
                              "L", -0.86, 0.6, "L", -0.62, 0.36, "L", -0.62, 0, -0.62, -0.45, -0.46, -0.84,
                              0, -0.84)), Cs(0, 0.76, 0.17), Cs(0, -0.9, 0.11)],
    "note": lambda: [Es(-0.3, 0.6, 0.34, 0.25), Rs(-0.02, -0.95, 0.15, 1.55), Ps([(0.13, -0.95), (0.62, -0.6),
                                                                                  (0.62, -0.28), (0.13, -0.6)])],
    "paw": lambda: [Es(0, 0.42, 0.5, 0.41), Es(-0.64, -0.1, 0.19, 0.25), Es(-0.25, -0.56, 0.2, 0.27),
                    Es(0.25, -0.56, 0.2, 0.27), Es(0.64, -0.1, 0.19, 0.25)],
    "fish": lambda: [Es(-0.12, 0, 0.72, 0.46), Ps([(0.42, 0), (1, -0.52), (1, 0.52)]), Cs(-0.46, -0.1, 0.1, True)],
    "bone": lambda: [Rs(-0.6, -0.17, 1.2, 0.34), Cs(-0.66, -0.22, 0.25), Cs(-0.66, 0.22, 0.25),
                     Cs(0.66, -0.22, 0.25), Cs(0.66, 0.22, 0.25)],
    "cloud": lambda: [Cs(-0.46, 0.16, 0.42), Cs(0.04, -0.16, 0.56), Cs(0.5, 0.18, 0.4), Rs(-0.46, 0.16, 0.96, 0.42)],
    "rocket": lambda: [solid(Bz(0, -1, 0.46, -0.6, 0.42, 0.2, 0.3, 0.56, "L", -0.3, 0.56, -0.42, 0.2,
                                -0.46, -0.6, 0, -1)), Cs(0, -0.26, 0.17, True),
                       Ps([(0.3, 0.08), (0.72, 0.62), (0.3, 0.56)]), Ps([(-0.3, 0.08), (-0.72, 0.62), (-0.3, 0.56)]),
                       Ps([(-0.17, 0.62), (0.17, 0.62), (0, 1)])],
    "ghost": lambda: [solid(Bz(-0.76, 0.96, "L", -0.76, -0.2, -0.76, -0.76, -0.4, -1, 0, -1, 0.4, -1, 0.76,
                               -0.76, 0.76, -0.2, "L", 0.76, 0.96, "L", 0.45, 0.7, "L", 0.15, 0.96, "L", -0.15,
                               0.7, "L", -0.45, 0.96)), Es(-0.26, -0.25, 0.12, 0.18, True),
                      Es(0.26, -0.25, 0.12, 0.18, True)],
    "eye": lambda: [solid(Bz(-1, 0, -0.5, -0.72, 0.5, -0.72, 1, 0, 0.5, 0.72, -0.5, 0.72, -1, 0)),
                    Cs(0, 0, 0.42, True), Cs(0, 0, 0.25)],
    "smile": lambda: [Cs(0, 0, 1), Cs(-0.33, -0.25, 0.13, True), Cs(0.33, -0.25, 0.13, True),
                      hole(Bz(-0.56, 0.14, -0.4, 0.66, 0.4, 0.66, 0.56, 0.14, 0.3, 0.38, -0.3, 0.38, -0.56, 0.14))],
    "laugh": lambda: [Cs(0, 0, 1), Ps([(-0.58, -0.22), (-0.32, -0.42), (-0.12, -0.22), (-0.18, -0.16),
                                       (-0.32, -0.3), (-0.52, -0.16)], True),
                      Ps([(0.12, -0.22), (0.32, -0.42), (0.58, -0.22), (0.52, -0.16), (0.32, -0.3),
                          (0.18, -0.16)], True),
                      hole(Bz(-0.58, 0.06, "L", 0.58, 0.06, 0.58, 0.8, -0.58, 0.8, -0.58, 0.06))],
    "gift": lambda: [Rs(-0.86, -0.32, 1.72, 0.36, 0.05), Rs(-0.7, 0.06, 1.4, 0.9, 0.05),
                     Rs(-0.11, -0.32, 0.22, 1.28, 0, True), Cs(-0.27, -0.52, 0.19), Cs(0.27, -0.52, 0.19)],
    "bomb": lambda: [Cs(-0.1, 0.22, 0.72), Rs(0.12, -0.6, 0.32, 0.32, 0.05),
                     Ps(star_pts(0.5, -0.82, 0.24, 0.09, 8)), Cs(-0.36, -0.02, 0.14, True)],
    "die": lambda: [Rs(-0.9, -0.9, 1.8, 1.8, 0.3), Cs(-0.45, -0.45, 0.17, True), Cs(0, 0, 0.17, True),
                    Cs(0.45, 0.45, 0.17, True)],
    "card": lambda: [Rs(-0.66, -0.96, 1.32, 1.92, 0.16), Rs(-0.48, -0.78, 0.96, 1.56, 0.08, True),
                     Ps(star_pts(0, 0.04, 0.36, 0.15))],
    "cat": lambda: [Cs(0, 0.16, 0.76), Ps([(-0.74, -0.04), (-0.64, -0.96), (-0.14, -0.56)]),
                    Ps([(0.74, -0.04), (0.64, -0.96), (0.14, -0.56)]), Es(-0.28, 0.06, 0.1, 0.16, True),
                    Es(0.28, 0.06, 0.1, 0.16, True), Ps([(-0.11, 0.33), (0.11, 0.33), (0, 0.44)], True)],
    "sock": lambda: [solid(Bz(-0.36, -1, "L", 0.26, -1, "L", 0.26, 0.2, 0.26, 0.36, 0.36, 0.4, 0.56, 0.45,
                              0.96, 0.55, 0.96, 1, 0.56, 1, "L", -0.2, 1, -0.56, 1, -0.66, 0.74, -0.6, 0.5,
                              "L", -0.36, 0.05)), Rs(-0.36, -0.8, 0.62, 0.13, 0, True)],
    "pin": lambda: [solid(Bz(0, 1, -0.2, 0.6, -0.75, 0.1, -0.75, -0.25, -0.75, -0.7, -0.4, -1, 0, -1,
                             0.4, -1, 0.75, -0.7, 0.75, -0.25, 0.75, 0.1, 0.2, 0.6, 0, 1)), Cs(0, -0.27, 0.27, True)],
    "sword": lambda: [Ps([(0, -1.04), (0.12, -0.8), (0.12, 0.36), (-0.12, 0.36), (-0.12, -0.8)]),
                      Rs(-0.5, 0.36, 1.0, 0.15, 0.05), Rs(-0.08, 0.5, 0.16, 0.36), Cs(0, 0.9, 0.11)],
    "potion": lambda: [Rs(-0.17, -0.9, 0.34, 0.36), Rs(-0.23, -1, 0.46, 0.16, 0.04),
                       solid(Bz(-0.17, -0.6, "L", 0.17, -0.6, "L", 0.17, -0.3, 0.6, -0.15, 0.8, 0.15, 0.8, 0.4,
                                0.8, 0.8, 0.45, 1, 0, 1, -0.45, 1, -0.8, 0.8, -0.8, 0.4, -0.8, 0.15, -0.6, -0.15,
                                -0.17, -0.3)), Cs(-0.2, 0.45, 0.12, True), Cs(0.25, 0.3, 0.08, True)],
    "book": lambda: [Rs(-0.8, -0.92, 1.6, 1.84, 0.12), Rs(-0.6, -0.92, 0.08, 1.84, 0, True),
                     Rs(-0.36, -0.52, 0.92, 0.22, 0.04, True)],
    "car": lambda: [solid(Bz(-0.95, 0.35, "L", -0.95, 0, -0.95, -0.1, -0.8, -0.15, -0.65, -0.15, "L", -0.45,
                             -0.55, -0.4, -0.62, -0.35, -0.65, -0.25, -0.65, "L", 0.35, -0.65, 0.45, -0.65, 0.5,
                             -0.6, 0.55, -0.55, "L", 0.75, -0.15, 0.9, -0.12, 0.95, -0.05, 0.95, 0.1, "L", 0.95,
                             0.35)), Ps([(-0.4, -0.2), (-0.26, -0.52), (-0.05, -0.52), (-0.05, -0.2)], True),
                    Ps([(0.05, -0.2), (0.05, -0.52), (0.32, -0.52), (0.5, -0.2)], True),
                    Cs(-0.5, 0.46, 0.25), Cs(0.5, 0.46, 0.25), Cs(-0.5, 0.46, 0.09, True), Cs(0.5, 0.46, 0.09, True)],
    "pizza": lambda: [Ps([(0, 1), (-0.74, -0.72), (0.74, -0.72)]), Rs(-0.86, -0.96, 1.72, 0.3, 0.15),
                      Cs(-0.2, -0.3, 0.13, True), Cs(0.22, -0.1, 0.12, True), Cs(0, 0.36, 0.1, True)],
    "mug": lambda: [Rs(-0.72, -0.62, 1.12, 1.44, 0.15), Rs(0.24, -0.32, 0.66, 0.82, 0.3),
                    Rs(0.4, -0.16, 0.34, 0.5, 0.15, True)],
    "phone": lambda: [Rs(-0.52, -1, 1.04, 2, 0.18), Rs(-0.4, -0.8, 0.8, 1.45, 0.05, True), Cs(0, 0.83, 0.08, True)],
    "camera": lambda: [Rs(-0.95, -0.5, 1.9, 1.3, 0.18), Rs(-0.36, -0.76, 0.72, 0.32, 0.08),
                       Cs(0, 0.15, 0.5, True), Cs(0, 0.15, 0.32)],
    "mic": lambda: [Rs(-0.32, -1, 0.64, 1.12, 0.32), Rs(-0.07, 0.1, 0.14, 0.72), Rs(-0.42, 0.8, 0.84, 0.15, 0.07),
                    Ps([(-0.55, -0.1), (-0.45, -0.1), (-0.45, 0.05), (-0.2, 0.3), (0.2, 0.3), (0.45, 0.05),
                        (0.45, -0.1), (0.55, -0.1), (0.55, 0.1), (0.25, 0.42), (-0.25, 0.42), (-0.55, 0.1)])],
    "target": lambda: [Cs(0, 0, 1), Cs(0, 0, 0.76, True), Cs(0, 0, 0.52), Cs(0, 0, 0.27, True)],
    "hourglass": lambda: [Ps([(-0.7, -0.96), (0.7, -0.96), (0.7, -0.8), (0.1, 0), (0.7, 0.8), (0.7, 0.96),
                              (-0.7, 0.96), (-0.7, 0.8), (-0.1, 0), (-0.7, -0.8)])],
    "lock": lambda: [Rs(-0.7, -0.1, 1.4, 1.05, 0.12), Rs(-0.48, -0.96, 0.96, 1.12, 0.48),
                     Rs(-0.3, -0.78, 0.6, 0.86, 0.3, True), Cs(0, 0.3, 0.14, True), Rs(-0.05, 0.3, 0.1, 0.36, 0, True)],
    "quote": lambda: [Cs(-0.42, -0.16, 0.32), Ps([(-0.74, -0.1), (-0.16, 0.02), (-0.5, 0.62)]),
                      Cs(0.42, -0.16, 0.32), Ps([(0.1, -0.1), (0.68, 0.02), (0.34, 0.62)])],
    "sparkle": lambda: [Ps(star_pts(0, 0, 1, 0.26, 4))],
    "cash": lambda: [Rs(-0.96, -0.56, 1.92, 1.12, 0.12), Cs(0, 0, 0.33, True), Cs(-0.7, -0.32, 0.08, True),
                     Cs(0.7, 0.32, 0.08, True)],
    "person": lambda: [Cs(0, -0.5, 0.38), solid(Bz(-0.76, 0.96, -0.76, 0.22, -0.4, 0.06, 0, 0.06, 0.4, 0.06,
                                                   0.76, 0.22, 0.76, 0.96))],
    "plus": lambda: [Rs(-0.21, -0.86, 0.42, 1.72, 0.08), Rs(-0.86, -0.21, 1.72, 0.42, 0.08)],
    "minus": lambda: [Rs(-0.86, -0.21, 1.72, 0.42, 0.08)],
    "x": lambda: [rot_cmds(Rs(-0.2, -0.95, 0.4, 1.9, 0.08), 45), rot_cmds(Rs(-0.2, -0.95, 0.4, 1.9, 0.08), -45)],
    "check": lambda: [Ps([(-0.92, 0.02), (-0.62, -0.28), (-0.24, 0.1), (0.66, -0.8), (0.96, -0.5), (-0.24, 0.7)])],
    "swap": lambda: [Ps([(-0.9, -0.52), (0.3, -0.52), (0.3, -0.86), (0.92, -0.36), (0.3, 0.14), (0.3, -0.2),
                         (-0.9, -0.2)]), Ps([(0.9, 0.2), (-0.3, 0.2), (-0.3, -0.14), (-0.92, 0.36), (-0.3, 0.86),
                                             (-0.3, 0.52), (0.9, 0.52)])],
    "stop": lambda: [Ps([(math.cos(math.radians(22.5 + 45 * k)), math.sin(math.radians(22.5 + 45 * k)))
                         for k in range(8)]), Rs(-0.56, -0.15, 1.12, 0.3, 0.05, True)],
    "warning": lambda: [Ps([(0, -0.96), (1, 0.84), (-1, 0.84)]), Rs(-0.08, -0.36, 0.16, 0.66, 0.06, True),
                        Cs(0, 0.55, 0.1, True)],
    "dice": lambda: ICONS["die"](),
    "back": lambda: [rot_cmds(c, 180) for c in ICONS["arrow"]()],
    "up": lambda: [rot_cmds(c, -90) for c in ICONS["arrow"]()],
    "down": lambda: [rot_cmds(c, 90) for c in ICONS["arrow"]()],
    "finish": lambda: [Rs(-0.86, -0.86, 1.72, 1.72)] + [Rs(-0.86 + 0.43 * c, -0.86 + 0.43 * r, 0.43, 0.43, 0, True)
                                                       for r in range(4) for c in range(4) if (r + c) % 2],
    "anchor": lambda: [Cs(0, -0.78, 0.2), Cs(0, -0.78, 0.09, True), Rs(-0.08, -0.6, 0.16, 1.42, 0.04),
                       Rs(-0.46, -0.44, 0.92, 0.15, 0.06),
                       Ps([(0.84 * math.cos(math.radians(a)), 0.06 + 0.84 * math.sin(math.radians(a)))
                           for a in range(10, 171, 8)] +
                          [(0.66 * math.cos(math.radians(a)), 0.06 + 0.66 * math.sin(math.radians(a)))
                           for a in range(170, 9, -8)]),
                       Ps([(-0.98, -0.02), (-0.6, 0.12), (-0.88, 0.36)]),
                       Ps([(0.98, -0.02), (0.6, 0.12), (0.88, 0.36)])],
    "boat": lambda: [Ps([(-0.96, 0.32), (0.96, 0.32), (0.62, 0.86), (-0.62, 0.86)]),
                     Rs(-0.06, -0.98, 0.12, 1.32, 0.03), Ps([(0.12, -0.9), (0.12, 0.2), (0.82, 0.2)]),
                     Ps([(-0.12, -0.58), (-0.12, 0.2), (-0.66, 0.2)])],
    "plane": lambda: [Es(0, 0, 0.15, 0.96),
                      Ps([(-0.96, 0.18), (-0.1, -0.32), (0.1, -0.32), (0.96, 0.18), (0.96, 0.36), (0.1, 0.12),
                          (-0.1, 0.12), (-0.96, 0.36)]),
                      Ps([(-0.42, 0.84), (-0.06, 0.58), (0.06, 0.58), (0.42, 0.84), (0.42, 0.97), (0.06, 0.84),
                          (-0.06, 0.84), (-0.42, 0.97)])],
    "ball": lambda: [Cs(0, 0, 0.96), Rs(-0.9, -0.05, 1.8, 0.1, 0, True), Rs(-0.05, -0.9, 0.1, 1.8, 0, True)] + [
        Ps([(sx * (-1.3 + R * math.cos(math.radians(a))), R * math.sin(math.radians(a)))
            for R, rng in ((1.0, range(-38, 39, 4)), (0.9, range(38, -39, -4))) for a in rng], True)
        for sx in (1, -1)],
    "duck": lambda: [Es(0.12, 0.38, 0.78, 0.44), Cs(-0.42, -0.32, 0.36),
                     Ps([(-0.7, -0.42), (-1.0, -0.27), (-0.7, -0.14)]), Cs(-0.48, -0.42, 0.08, True),
                     Ps([(0.7, 0.22), (1.0, -0.2), (0.88, 0.44)])],
    "bird": lambda: ICONS["duck"](),
    "flower": lambda: [Cs(0.36 * math.cos(math.radians(a)), -0.32 + 0.36 * math.sin(math.radians(a)), 0.3)
                       for a in range(-90, 270, 72)] + [Cs(0, -0.32, 0.2), Rs(-0.06, 0.1, 0.12, 0.88, 0.04),
                                                         Es(0.3, 0.6, 0.26, 0.12)],
    "map": lambda: [Ps([(-0.96, -0.72), (-0.32, -0.92), (0.32, -0.72), (0.96, -0.92), (0.96, 0.72), (0.32, 0.92),
                        (-0.32, 0.72), (-0.96, 0.92)]),
                    Rs(-0.35, -0.78, 0.06, 1.38, 0, True), Rs(0.29, -0.6, 0.06, 1.38, 0, True)],
    "dog": lambda: [Cs(0, 0.08, 0.66), Es(-0.66, -0.02, 0.24, 0.52), Es(0.66, -0.02, 0.24, 0.52),
                    Cs(-0.24, -0.04, 0.1, True), Cs(0.24, -0.04, 0.1, True), Es(0, 0.34, 0.18, 0.13, True)],
}
ICON_WORDS = {"question": "?", "exclaim": "!", "hash": "#"}


def icon_names():
    return sorted(ICONS) + sorted(ICON_WORDS)


def known_icon(name):
    n = str(name or "").strip()
    return (n.lower() in ICONS or n.lower() in ICON_WORDS or n.lower().startswith("letter:")
            or (len(n) == 1 and not n.isspace()) or (n.isdigit() and len(n) <= 2))


def draw_icon(page, name, cx, cy, size, colour):
    """An icon, size points across, centred on cx, cy. Single letters and numbers work too ("A", "7")."""
    n = str(name or "star").strip()
    key = n.lower()
    if key in ICONS:
        cmds = []
        for shape in ICONS[key]():
            for c in shape:
                if c[0] == "Z":
                    cmds.append(c)
                else:
                    v = list(c[1:])
                    for i in range(0, len(v), 2):
                        v[i] = cx + v[i] * size / 2
                        v[i + 1] = cy + v[i + 1] * size / 2
                    cmds.append((c[0],) + tuple(v))
        page.path(cmds, fill=colour)
        return
    ch = ICON_WORDS.get(key) or (n[7:] if key.startswith("letter:") else n)
    f = font_for("heavy")
    size_t = size * 0.92
    while measure(f, ch, size_t) > size * 0.98 and size_t > 4:
        size_t *= 0.92
    page.text(ch, cx, cy + size_t * 0.36, f, size_t, colour, align="center")


# ---------------------------------------------------------------- cards

def card_frame(page, x, y, w, h, colour, light=WHITE):
    """The card's shape: a thin white edge (so a slightly crooked cut doesn't show), then the frame."""
    m = 2.4 * MM
    page.rect(x, y, w, h, fill=light)
    page.rect(x + m, y + m, w - 2 * m, h - 2 * m, fill=colour, r=3 * MM)
    return m


def draw_card(page, x, y, card, deck, look, art=None, w=CARD_W, h=CARD_H):
    """A game card: the title on the deck's colour, a picture (or an icon), what the card does, and the deck."""
    col = hexrgb(deck.get("colour"), look["colours"][0])
    on = ink_on(col)
    m = card_frame(page, x, y, w, h, col)
    disp, body, bold = look["display_font"], font_for("body"), font_for("bold")
    title = str(card.get("title") or "").strip()
    head = 13 * MM
    tsize, _l, tok = page.box_text(title, x + m + 3 * MM, y + m + 1.2 * MM, w - 2 * m - 6 * MM, head - 2 * MM, disp,
                                   15, 7.5, on, most_lines=2, leading=1.05,
                                   what=f'Card "{title}": the title doesn\'t fit. Make it shorter (about 18 letters).')
    if tok and tsize < 10:
        page.pdf.note(f'Card "{short(title)}": the title only fits small. About 18 letters reads best.')
    px, py = x + m + 2 * MM, y + m + head
    pw, ph = w - 2 * m - 4 * MM, h - 2 * m - head - 6.5 * MM
    page.rect(px, py, pw, ph, fill=WHITE, r=2 * MM)
    art_h = ph * 0.47
    if art and Path(art).is_file():
        page.image(art, px + 1.5 * MM, py + 1.5 * MM, pw - 3 * MM, art_h - 1.5 * MM, round_r=1.5 * MM)
    else:
        tint = mix(col, WHITE, 0.82)
        r = min(pw, art_h) * 0.4
        page.circle(px + pw / 2, py + art_h / 2 + 1 * MM, r, fill=tint)
        draw_icon(page, card.get("icon") or deck.get("icon") or "star", px + pw / 2, py + art_h / 2 + 1 * MM,
                  r * 1.25, col)
    text = str(card.get("text") or "").strip()
    tx, ty, tw, th = px + 3 * MM, py + art_h + 1.5 * MM, pw - 6 * MM, ph - art_h - 3 * MM
    bsize, _l, bok = page.box_text(text, tx, ty, tw, th, body, 10.5, 6.4, (0.1, 0.1, 0.12), leading=1.16,
                                   what=f'Card "{short(title)}": the words don\'t fit, even small. Cut them to about '
                                        '25 words.')
    if bok and bsize < 8:
        page.pdf.note(f'Card "{short(title)}": the words only fit very small. About 25 words is easy to read.')
    foot_y = y + h - m - 6.2 * MM
    page.box_text(str(deck.get("name") or ""), x + m + 3 * MM, foot_y + 0.4 * MM, w - 2 * m - 16 * MM, 5 * MM,
                  bold, 6.5, 5, on, align="left", most_lines=1, tracking=0.3)
    if card.get("value") not in (None, ""):
        v = str(card["value"])
        page.circle(x + w - m - 5.2 * MM, foot_y + 2.9 * MM, 2.6 * MM, fill=WHITE)
        page.box_text(v, x + w - m - 7.8 * MM, foot_y + 0.6 * MM, 5.2 * MM, 4.6 * MM, font_for("heavy"), 9, 5,
                      col, most_lines=1)


def draw_back(page, x, y, deck, look, game_name, w=CARD_W, h=CARD_H):
    """The back of a deck's cards: its colour, a pattern of its icon, and its name."""
    col = hexrgb(deck.get("colour"), look["colours"][0])
    on = ink_on(col)
    m = card_frame(page, x, y, w, h, col)
    page.save()
    page.clip(rrect(x + m, y + m, w - 2 * m, h - 2 * m, 3 * MM))
    page.alpha(0.14)
    step = 9 * MM
    icon = deck.get("icon") or "star"
    for r in range(int(h / step) + 2):
        for c in range(int(w / step) + 2):
            ox = x + m + c * step + (step / 2 if r % 2 else 0)
            draw_icon(page, icon, ox, y + m + r * step, 4.2 * MM, on)
    page.restore()
    page.rect(x + m + 2 * MM, y + m + 2 * MM, w - 2 * m - 4 * MM, h - 2 * m - 4 * MM, stroke=on, lw=0.8, r=2 * MM)
    cx, cy = x + w / 2, y + h * 0.4
    page.circle(cx, cy, 13 * MM, fill=WHITE)
    page.circle(cx, cy, 13 * MM, stroke=col, lw=2)
    draw_icon(page, icon, cx, cy, 15 * MM, col)
    page.box_text(str(deck.get("name") or ""), x + m + 4 * MM, y + h * 0.58, w - 2 * m - 8 * MM, 14 * MM,
                  look["display_font"], 17, 8, on, most_lines=2, leading=1.02)
    page.box_text(str(game_name), x + m + 4 * MM, y + h - m - 9 * MM, w - 2 * m - 8 * MM, 5 * MM, font_for("bold"),
                  7, 5, on, most_lines=1, tracking=0.4)


def card_sheet_slots(paper, w=CARD_W, h=CARD_H):
    """Where the cards go on a page: 3 by 3, touching, so a paper trimmer cuts two cards at once."""
    pw, ph = PAPER[paper]
    cols, rows = 3, 3
    gx, gy = (pw - cols * w) / 2, (ph - rows * h) / 2
    return [(gx + c * w, gy + r * h) for r in range(rows) for c in range(cols)], (gx, gy, cols, rows)


def cut_marks(page, gx, gy, cols, rows, w, h, colour=(0.55, 0.55, 0.58)):
    """Light lines on the cuts, and ticks in the margin to line up a ruler."""
    for c in range(cols + 1):
        x = gx + c * w
        page.line(x, gy, x, gy + rows * h, colour, 0.35)
        page.line(x, gy - 4.5 * MM, x, gy - 1 * MM, (0.2, 0.2, 0.2), 0.5)
        page.line(x, gy + rows * h + 1 * MM, x, gy + rows * h + 4.5 * MM, (0.2, 0.2, 0.2), 0.5)
    for r in range(rows + 1):
        y = gy + r * h
        page.line(gx, y, gx + cols * w, y, colour, 0.35)
        page.line(gx - 4.5 * MM, y, gx - 1 * MM, y, (0.2, 0.2, 0.2), 0.5)
        page.line(gx + cols * w + 1 * MM, y, gx + cols * w + 4.5 * MM, y, (0.2, 0.2, 0.2), 0.5)


# ---------------------------------------------------------------- pieces

PAWN_W, PAWN_FACE, PAWN_FOOT = 24 * MM, 32 * MM, 12 * MM


def draw_pawn(page, x, y, pawn, look):
    """A stand-up pawn: cut it out, fold it in the middle (pictures outside), glue the two halves
    together, and fold the pale ends out opposite ways so it stands."""
    col = hexrgb(pawn.get("colour"), look["colours"][0])
    on = ink_on(col)
    w, f, ft = PAWN_W, PAWN_FACE, PAWN_FOOT
    total = 2 * f + 2 * ft
    page.rect(x, y, w, total, stroke=(0.2, 0.2, 0.2), lw=0.6)
    page.rect(x, y, w, ft, fill=mix(col, WHITE, 0.55))
    page.rect(x, y + ft + 2 * f, w, ft, fill=mix(col, WHITE, 0.55))
    for k, (fy, flip) in enumerate(((y + ft, True), (y + ft + f, False))):
        page.save()
        if flip:
            page.rotate(180, x + w / 2, fy + f / 2)
        page.rect(x, fy, w, f, fill=col)
        page.circle(x + w / 2, fy + f * 0.4, w * 0.34, fill=WHITE)
        art = pawn.get("_art")
        if art and Path(art).is_file():
            page.image(art, x + w / 2 - w * 0.31, fy + f * 0.4 - w * 0.31, w * 0.62, w * 0.62, circle=True)
        else:
            draw_icon(page, pawn.get("icon") or "person", x + w / 2, fy + f * 0.4, w * 0.42, col)
        page.box_text(str(pawn.get("name") or ""), x + 1.5 * MM, fy + f * 0.76, w - 3 * MM, f * 0.2,
                      font_for("bold"), 8, 4.5, on, most_lines=2, leading=1.0,
                      what=f'Pawn "{pawn.get("name")}": the name doesn\'t fit. Keep pawn names to about 12 letters.')
        page.restore()
    dash = [2.2, 1.6]
    for yy in (y + ft, y + ft + f, y + ft + 2 * f):
        page.line(x - 1.5 * MM, yy, x + w + 1.5 * MM, yy, (0.25, 0.25, 0.25), 0.6, dash=dash)
    return w, total


TOKEN_D = 24 * MM


def draw_token(page, cx, cy, token, look, d=TOKEN_D):
    col = hexrgb(token.get("colour"), look["colours"][1])
    page.circle(cx, cy, d / 2, fill=col, stroke=(0.2, 0.2, 0.2), lw=0.5)
    page.circle(cx, cy, d / 2 - 1.6 * MM, stroke=WHITE, lw=1.0)
    art = token.get("_art")
    if art and Path(art).is_file():
        page.image(art, cx - d * 0.34, cy - d * 0.34, d * 0.68, d * 0.68, circle=True)
    else:
        draw_icon(page, token.get("icon") or "coin", cx, cy, d * 0.52, ink_on(col))
    if token.get("value") not in (None, ""):
        v = str(token["value"])
        page.circle(cx + d * 0.3, cy + d * 0.3, d * 0.16, fill=WHITE)
        page.box_text(v, cx + d * 0.3 - d * 0.14, cy + d * 0.3 - d * 0.12, d * 0.28, d * 0.24, font_for("heavy"),
                      8, 4, col, most_lines=1)


DIE = 22 * MM


def pips(page, cx, cy, s, n, colour):
    spots = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)],
             4: [(-1, -1), (1, -1), (-1, 1), (1, 1)], 5: [(-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)],
             6: [(-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1)]}[n]
    for a, b in spots:
        page.circle(cx + a * s * 0.27, cy + b * s * 0.27, s * 0.09, fill=colour)


def draw_die(page, x, y, faces, colour, look, s=DIE):
    """A die to fold: six faces in a cross, with glue tabs. Opposite faces add up to 7 on a normal die."""
    order = [(1, 0), (0, 1), (1, 1), (2, 1), (3, 1), (1, 2)]   # top, left, front, right, back, bottom
    labels = [faces[0], faces[1], faces[2], faces[4], faces[3], faces[5]] if len(faces) == 6 else faces
    # with 1..6: top 1, left 2, front 3, right 5, back 4, bottom 6, so 1-6, 2-5 and 3-4 face away
    tabs = [((0, 1), "top"), ((2, 1), "top"), ((3, 1), "top"), ((0, 1), "bottom"), ((2, 1), "bottom"),
            ((3, 1), "bottom"), ((3, 1), "right")]
    t = s * 0.28
    for (c, r), side in tabs:
        fx, fy = x + c * s, y + r * s
        if side == "top":
            pts = [(fx, fy), (fx + s * 0.18, fy - t), (fx + s * 0.82, fy - t), (fx + s, fy)]
        elif side == "bottom":
            pts = [(fx, fy + s), (fx + s * 0.18, fy + s + t), (fx + s * 0.82, fy + s + t), (fx + s, fy + s)]
        else:
            pts = [(fx + s, fy), (fx + s + t, fy + s * 0.18), (fx + s + t, fy + s * 0.82), (fx + s, fy + s)]
        page.poly(pts, fill=(0.93, 0.93, 0.93), stroke=(0.2, 0.2, 0.2), lw=0.5)
    on = ink_on(colour)
    for (c, r), lab in zip(order, labels):
        fx, fy = x + c * s, y + r * s
        page.rect(fx, fy, s, s, fill=colour, stroke=(0.2, 0.2, 0.2), lw=0.5)
        lab = str(lab).strip()
        if lab.isdigit() and 1 <= int(lab) <= 6:
            pips(page, fx + s / 2, fy + s / 2, s, int(lab), on)
        elif known_icon(lab) and lab.lower() in ICONS:
            draw_icon(page, lab, fx + s / 2, fy + s / 2, s * 0.6, on)
        else:
            page.box_text(lab, fx + 1.5 * MM, fy + 1.5 * MM, s - 3 * MM, s - 3 * MM, font_for("heavy"), 14, 5, on,
                          leading=1.0, what=f'The die face "{lab}" doesn\'t fit: use a word of up to 8 letters, '
                                            "a number or an icon.")
    return 4 * s + t, 3 * s



# ---------------------------------------------------------------- the game, as game.json says it

BUILT_IN = {
    "start": {"name": "Start", "icon": "flag", "does": "Everyone starts here."},
    "finish": {"name": "Finish", "icon": "finish", "does": "Get here first to win."},
    "jump": {"name": "Shortcut", "icon": "arrow", "does": "Land where an arrow starts? Follow it."},
}
PAPER_INK = (0.1, 0.1, 0.12)


def players_range(g):
    m = [int(x) for x in re.findall(r"\d+", str(g.get("players") or "2-4"))]
    return (min(m), max(m)) if m else (2, 4)


def accent_on_white(c):
    return c if lum(c) < 0.55 else mix(c, BLACK, 0.4)


class Game:
    """game.json, with the gaps filled in: every colour, every pawn, every space."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.raw = read_json(self.folder / "game.json")
        if not isinstance(self.raw, dict):
            die("game.json should be one { ... } block. Start again with: boardgame.py new")
        g = self.raw
        self.issues = []
        self.kind = "roast" if str(g.get("kind", "board")).lower() == "roast" else "board"
        self.name = str(g.get("name") or self.folder.name).strip()
        self.tagline = str(g.get("tagline") or "").strip()
        st = str(g.get("style") or ("roast" if self.kind == "roast" else "playful")).lower()
        if st not in STYLES:
            self.issues.append(f'"{st}" isn\'t a style. Pick one of: {", ".join(STYLES)}. It\'s drawn as playful for now.')
            st = "playful"
        base = STYLES[st]
        cols = [hexrgb(c) for c in base["colours"]]
        over = g.get("colours")
        if isinstance(over, list):
            for i, c in enumerate(over[:12]):
                if i < len(cols):
                    cols[i] = hexrgb(c, cols[i])
                else:
                    cols.append(hexrgb(c, cols[i % 6]))
        self.look = {"style": st, "bg": hexrgb(base["bg"]), "ink": hexrgb(base["ink"]), "colours": cols,
                     "display_font": display_font(st)}
        self.accent = accent_on_white(cols[0])
        paper = str(g.get("paper") or "letter").lower()
        self.paper = paper if paper in PAPER else "letter"
        self.lo, self.hi = players_range(g)
        if self.kind == "board":
            self._board()
        else:
            self._roast()

    def col(self, i):
        return self.look["colours"][i % len(self.look["colours"])]

    def art(self, *names):
        for n in names:
            for ext in (".jpg", ".jpeg", ".png"):
                p = self.folder / "art" / (n + ext)
                if p.is_file():
                    return p
        return None

    # -- board games
    def _board(self):
        g = self.raw
        b = g.get("board") if isinstance(g.get("board"), dict) else {}
        self.layout = str(b.get("layout") or "track").lower()
        if self.layout not in ("track", "loop", "grid", "map", "none"):
            self.issues.append(f'board.layout "{self.layout}" isn\'t one of track, loop, grid, map or none.')
            self.layout = "track"
        self.size = str(b.get("size") or "medium").lower()
        if self.size not in ("small", "medium", "big"):
            self.size = "medium"
        kinds = {}
        order = [1, 0, 4, 5, 3, 2]
        custom = b.get("kinds") if isinstance(b.get("kinds"), dict) else {}
        for i, (k, v) in enumerate(custom.items()):
            v = dict(v) if isinstance(v, dict) else {"name": str(v)}
            kinds[str(k)] = v
        for k, v in BUILT_IN.items():
            kinds[k] = {**v, **kinds.get(k, {})}
        n_custom = 0
        for k, v in kinds.items():
            if "colour" not in v and "color" in v:
                v["colour"] = v["color"]
            if k == "start":
                default = self.col(3)
            elif k == "finish":
                default = self.col(2)
            elif k == "jump":
                default = self.col(5)
            else:
                default = self.col(order[n_custom % 6])
                n_custom += 1
            v["_rgb"] = hexrgb(v.get("colour"), default)
            v.setdefault("name", k.title())
            v.setdefault("icon", "star")
        self.kinds = kinds
        self.spaces, self.jumps, self.places, self.paths = [], [], [], []
        self.cells, self.blocked = {}, set()
        if self.layout in ("track", "loop"):
            self._track_spaces(b)
        elif self.layout == "grid":
            gr = b.get("grid") if isinstance(b.get("grid"), dict) else {}
            self.rows = max(2, min(26, int(gr.get("rows") or 8)))
            self.cols = max(2, min(26, int(gr.get("cols") or 8)))
            for k, v in (b.get("special") or {}).items():
                cell = str(k).upper().strip()
                if not re.fullmatch(r"[A-Z]\d{1,2}", cell) or ord(cell[0]) - 65 >= self.cols \
                        or not 1 <= int(cell[1:]) <= self.rows:
                    self.issues.append(f'board.special "{k}" isn\'t a square on a {self.cols}x{self.rows} grid '
                                       f'(columns A-{chr(64 + self.cols)}, rows 1-{self.rows}).')
                    continue
                self.cells[cell] = v if isinstance(v, dict) else {"kind": str(v)}
            for k in b.get("blocked") or []:
                self.blocked.add(str(k).upper().strip())
        elif self.layout == "map":
            pl = b.get("places") or []
            for i, p in enumerate(pl):
                p = dict(p) if isinstance(p, dict) else {"name": str(p)}
                p.setdefault("name", f"Place {i + 1}")
                self.places.append(p)
            names = {p["name"] for p in self.places}
            for pth in b.get("paths") or []:
                if isinstance(pth, (list, tuple)) and len(pth) == 2 and all(x in names for x in pth):
                    self.paths.append(tuple(pth))
                else:
                    self.issues.append(f"board.paths {json.dumps(pth)} should join two places by their names.")
            self._place_map()
        used = set()
        for s in self.spaces:
            used.add(s.get("kind"))
        for c in self.cells.values():
            used.add(c.get("kind"))
        for p in self.places:
            used.add(p.get("kind"))
        used.discard(None)
        for k in sorted(used - set(self.kinds)):
            self.issues.append(f'The board uses a "{k}" space, but board.kinds doesn\'t say what it is. Add it, '
                               f'like "{k}": {{"name": "...", "does": "...", "icon": "star"}}.')
            self.kinds[k] = {"name": k.title(), "icon": "star", "does": "", "_rgb": self.col(1)}
        self.used_kinds = [k for k in self.kinds if k in used]
        # decks
        self.decks = []
        for i, d in enumerate(g.get("decks") or []):
            if not isinstance(d, dict):
                continue
            d = dict(d)
            d.setdefault("name", f"Deck {i + 1}")
            if "colour" not in d and "color" in d:
                d["colour"] = d["color"]
            d["colour"] = d.get("colour") or "#%02X%02X%02X" % tuple(int(v * 255) for v in self.col([1, 0, 4, 5, 3, 2][i % 6]))
            cards = []
            for c in d.get("cards") or []:
                c = dict(c) if isinstance(c, dict) else {"title": str(c)}
                try:
                    c["count"] = max(0, min(60, int(c.get("count", 1))))
                except (TypeError, ValueError):
                    self.issues.append(f'Card "{c.get("title")}": count should be a number.')
                    c["count"] = 1
                cards.append(c)
            d["cards"] = cards
            self.decks.append(d)
        # pieces
        pc = g.get("pieces") if isinstance(g.get("pieces"), dict) else {}
        self.pawns = []
        for i, p in enumerate(pc.get("pawns") or []):
            p = dict(p) if isinstance(p, dict) else {"name": str(p)}
            if "colour" not in p and "color" in p:
                p["colour"] = p["color"]
            p.setdefault("colour", "#%02X%02X%02X" % tuple(int(v * 255) for v in self.col(i)))
            self.pawns.append(p)
        self.pawns_added = 0
        while self.layout != "none" and len(self.pawns) < self.hi:
            i = len(self.pawns)
            self.pawns.append({"name": f"Player {i + 1}", "icon": "person",
                               "colour": "#%02X%02X%02X" % tuple(int(v * 255) for v in self.col(i))})
            self.pawns_added += 1
        for p in self.pawns:
            a = self.art("pawn-" + slugify(p.get("name")))
            if a:
                p["_art"] = a
        self.tokens = []
        for i, t in enumerate(pc.get("tokens") or []):
            t = dict(t) if isinstance(t, dict) else {"name": str(t)}
            if "colour" not in t and "color" in t:
                t["colour"] = t["color"]
            try:
                t["count"] = max(0, min(150, int(t.get("count", 10))))
            except (TypeError, ValueError):
                t["count"] = 10
            a = self.art("token-" + slugify(t.get("name")))
            if a:
                t["_art"] = a
            self.tokens.append(t)
        dice = pc.get("dice", 1)
        self.die_faces = None
        self.dice = 0
        if isinstance(dice, dict):
            self.dice = int(dice.get("count", 1) or 0)
            faces = dice.get("faces")
            if isinstance(faces, list) and len(faces) == 6:
                self.die_faces = [str(f) for f in faces]
            elif faces is not None:
                self.issues.append("pieces.dice.faces should list exactly 6 faces.")
        else:
            try:
                self.dice = int(dice or 0)
            except (TypeError, ValueError):
                self.dice = 1
        self.print_die = bool(pc.get("print_die", True)) and self.dice > 0
        r = g.get("rules") if isinstance(g.get("rules"), dict) else {}
        self.rules = r
        self.goal = str(g.get("goal") or "").strip()

    def _track_spaces(self, b):
        sp = b.get("spaces", 30)
        if isinstance(sp, list):
            spaces = [dict(s) if isinstance(s, dict) else ({"kind": str(s)} if s else {}) for s in sp]
        else:
            try:
                n = int(sp)
            except (TypeError, ValueError):
                n = 30
                self.issues.append("board.spaces should be a number (like 40) or a list.")
            spaces = [{} for _ in range(max(4, min(120, n)))]
        n = len(spaces)
        for k, v in (b.get("special") or {}).items():
            try:
                i = int(k) - 1
            except ValueError:
                self.issues.append(f'board.special "{k}" should be a space number (1 to {n}).')
                continue
            if not 0 <= i < n:
                self.issues.append(f"board.special {k}: there's no space {k} (the spaces go 1 to {n}).")
                continue
            spaces[i].update(v if isinstance(v, dict) else {"kind": str(v)})
        if self.layout == "track":
            spaces[0].setdefault("kind", "start")
            spaces[-1].setdefault("kind", "finish")
        else:
            spaces[0].setdefault("kind", "start")
        for j in b.get("jumps") or []:
            try:
                a, z = int(j.get("from")) - 1, int(j.get("to")) - 1
            except (TypeError, ValueError, AttributeError):
                self.issues.append(f"board.jumps {json.dumps(j)} needs a from and a to (space numbers).")
                continue
            if not (0 <= a < n and 0 <= z < n) or a == z:
                self.issues.append(f"board.jumps from {a + 1} to {z + 1}: both have to be spaces 1 to {n}, "
                                   "and different.")
                continue
            if spaces[a].get("kind") not in (None, "jump"):
                self.issues.append(f"Space {a + 1} is a {spaces[a]['kind']} space and an arrow's start: "
                                   "move the arrow, or the special space.")
            spaces[a]["kind"] = "jump"
            spaces[a]["to"] = z
            self.jumps.append((a, z, j.get("name")))
        self.spaces = spaces

    def _place_map(self):
        """Places without x and y go where there's the most room: as far as possible from every other place."""
        def has_xy(p):
            return all(isinstance(p.get(k), (int, float)) for k in ("x", "y"))
        placed = []
        for p in self.places:
            if has_xy(p):
                p["x"] = min(1.0, max(0.0, float(p["x"])))
                p["y"] = min(1.0, max(0.0, float(p["y"])))
                placed.append((p["x"], p["y"]))
        grid = [((i + 0.5) / 9, (j + 0.5) / 7) for i in range(9) for j in range(7)]
        for p in self.places:
            if has_xy(p):
                continue
            if placed:
                best = max(grid, key=lambda c: min(math.hypot((c[0] - x) * 1.4, c[1] - y) for x, y in placed))
            else:
                best = grid[len(grid) // 2]
            p["x"], p["y"] = best
            placed.append(best)

    def all_cards(self):
        out = []
        for d in self.decks:
            for c in d["cards"]:
                out += [(c, d)] * c["count"]
        return out

    # -- roast decks
    def _roast(self):
        g = self.raw
        self.people = []
        for p in g.get("people") or []:
            p = dict(p) if isinstance(p, dict) else {"name": str(p)}
            p["name"] = str(p.get("name") or "").strip()
            if p["name"]:
                ph = p.get("photo")
                if ph:
                    pp = Path(ph) if Path(ph).is_absolute() else self.folder / ph
                    p["_photo"] = pp if pp.is_file() else None
                    if not pp.is_file():
                        self.issues.append(f"{p['name']}'s photo, {ph}, is gone. Add it again with the photo command.")
                self.people.append(p)
        self.material = []
        for i, m in enumerate(g.get("material") or [], 1):
            m = dict(m) if isinstance(m, dict) else {"text": str(m)}
            m.setdefault("id", i)
            self.material.append(m)
        self.rcards = []
        for c in g.get("cards") or []:
            c = dict(c) if isinstance(c, dict) else {"text": str(c)}
            c["type"] = str(c.get("type") or "story").lower()
            if c["type"] not in ROAST_TYPES:
                self.issues.append(f'A card is a "{c["type"]}" card: the types are {", ".join(ROAST_TYPES)}.')
                c["type"] = "story"
            self.rcards.append(c)
        try:
            self.vetoes = max(0, min(3, int(g.get("vetoes", 1))))
        except (TypeError, ValueError):
            self.vetoes = 1
            self.issues.append('"vetoes" should be a number (0 to 3): how many Not Tonight cards each person gets. '
                               'To give one person more, put "vetoes": 2 on them in "people".')
        for p in self.people:
            try:
                p["_vetoes"] = max(0, min(3, int(p.get("vetoes", self.vetoes))))
            except (TypeError, ValueError):
                p["_vetoes"] = self.vetoes
                self.issues.append(f'{p["name"]}\'s "vetoes" should be a number (0 to 3).')
        self.crown = bool(g.get("crown", True))

    def veto_total(self):
        return sum(p.get("_vetoes", 0) for p in self.people)

    def roast_total(self):
        """Every card a roast deck prints: the roast cards, how to play, the card types, Not Tonight, Best Sport."""
        return len(self.rcards) + 2 + self.veto_total() + (1 if self.crown else 0)

    def person(self, name):
        n = str(name or "").strip().lower()
        return next((p for p in self.people if p["name"].lower() == n), None)


# ---------------------------------------------------------------- the board

def board_canvas(game):
    """The board's size, and how it's split over pages: (W, H, tiles)."""
    pw, ph = PAPER[game.paper]
    m = 0.25 * 72
    if game.size == "small":
        W, H = ph - 2 * m, pw - 2 * m
        return W, H, [(ph, pw, 0, 0, W, H, "")]
    if game.size == "medium":
        tw, th = pw - 2 * m, ph - 2 * m
        return 2 * tw, th, [(pw, ph, 0, 0, tw, th, "left half"), (pw, ph, tw, 0, tw, th, "right half")]
    tw, th = ph - 2 * m, pw - 2 * m
    return 2 * tw, 2 * th, [(ph, pw, 0, 0, tw, th, "top left"), (ph, pw, tw, 0, tw, th, "top right"),
                            (ph, pw, 0, th, tw, th, "bottom left"), (ph, pw, tw, th, tw, th, "bottom right")]


def board_background(pg, game, W, H):
    lk = game.look
    pg.rect(0, 0, W, H, fill=lk["bg"])
    pg.save()
    pg.alpha(0.07)
    icons = [game.kinds[k]["icon"] for k in game.used_kinds if k not in ("start", "finish")] or ["star"]
    icons += [d.get("icon") for d in game.decks if d.get("icon")]
    step = min(W, H) / 9
    k = 0
    for r in range(int(H / step) + 1):
        for c in range(int(W / step) + 1):
            draw_icon(pg, icons[k % len(icons)], c * step + (step / 2 if r % 2 else 0) + step * 0.25,
                      r * step + step * 0.5, step * 0.34, lk["ink"])
            k += 1
    pg.restore()
    pg.rect(9, 9, W - 18, H - 18, stroke=lk["ink"], lw=3.2, r=16)
    pg.rect(15, 15, W - 30, H - 30, stroke=lk["ink"], lw=0.8, r=12)


def board_title(pg, game, x, y, w, h, align="center"):
    lk = game.look
    name_h = h * (0.68 if game.tagline else 0.95)
    pg.box_text(game.name, x, y, w, name_h, lk["display_font"], 96, 14, lk["ink"], align=align, most_lines=2,
                leading=1.0)
    if game.tagline:
        pg.box_text(game.tagline, x, y + name_h, w, h - name_h, font_for("bold"), 24, 7,
                    mix(lk["ink"], lk["bg"], 0.25), align=align, most_lines=1)


def legend_rows(game):
    rows = []
    for k in game.used_kinds:
        v = game.kinds[k]
        if k == "start" and not v.get("does"):
            continue
        rows.append((v["_rgb"], v.get("icon") or "star", str(v.get("name") or k), str(v.get("does") or "")))
    return rows


def draw_legend(pg, game, x, y, w, h, most_cols=3):
    """Every special space: its icon, its name and what it does, as big as fits."""
    rows = legend_rows(game)
    if not rows:
        return True
    ink = game.look["ink"]
    bold, body = font_for("bold"), font_for("body")
    for size in [x / 2 for x in range(30, 11, -1)]:
        for ncol in range(1, most_cols + 1):
            cw = (w - (ncol - 1) * 14) / ncol
            chip = size * 2.1
            tw = cw - chip - 6
            if tw < 60:
                break
            heights = []
            for _c, _i, name, does in rows:
                ls = wrap_words(body, f"{name}: {does}" if does else name, size, tw)
                heights.append(max(chip, len(ls) * size * 1.2) + size * 0.55)
            per = math.ceil(len(rows) / ncol)
            colh = [sum(heights[c * per:(c + 1) * per]) for c in range(ncol)]
            if max(colh) <= h:
                for i, (col, icon, name, does) in enumerate(rows):
                    c, r = divmod(i, per)
                    cx = x + c * (cw + 14)
                    cy = y + sum(heights[c * per:c * per + r])
                    pg.circle(cx + chip / 2, cy + chip / 2, chip / 2, fill=col)
                    draw_icon(pg, icon, cx + chip / 2, cy + chip / 2, chip * 0.58, ink_on(col))
                    ls = wrap_words(body, f"{name}: {does}" if does else name, size, tw)
                    th = len(ls) * size * 1.2
                    ty = cy + max(0, (chip - th) / 2)
                    base = ty + size * 0.86
                    for j, ln in enumerate(ls):
                        if j == 0 and ln.startswith(name):
                            wn = pg.text(name, cx + chip + 6, base, bold, size, ink)
                            pg.text(ln[len(name):], cx + chip + 6 + wn, base, body, size, ink)
                        else:
                            pg.text(ln, cx + chip + 6, base, body, size, ink)
                        base += size * 1.2
                return True
    pg.pdf.problem("The board's key (what each special space does) doesn't fit. Shorten the \"does\" lines "
                   "to about 8 words each.")
    return False


def space_disc(pg, game, cx, cy, d, space, number, tint_i):
    lk = game.look
    kind = space.get("kind")
    ink = lk["ink"]
    if kind:
        v = game.kinds.get(kind, {"_rgb": game.col(1), "icon": "star", "name": kind})
        col = v["_rgb"]
        pg.circle(cx, cy, d / 2, fill=col, stroke=ink, lw=max(1.2, d * 0.035))
        pg.circle(cx, cy, d / 2 - d * 0.07, stroke=WHITE, lw=max(0.6, d * 0.018))
        label = str(space.get("label") or v.get("name") or "")
        on = ink_on(col)
        if d >= 44 and label:
            draw_icon(pg, v.get("icon") or "star", cx, cy - d * 0.12, d * 0.38, on)
            size, lines, ok = fit_lines(font_for("heavy"), label, d * 0.74, d * 0.26, d * 0.16, 5.2, 1.0, 2)
            if ok:
                pg.lines(lines, cx, cy + d * 0.12, font_for("heavy"), size, on, "center", 1.0)
        else:
            draw_icon(pg, v.get("icon") or "star", cx, cy, d * 0.52, on)
    else:
        c = mix(game.col(tint_i % 2), WHITE, 0.62)
        if lk["style"] in ("spooky", "sleek", "roast"):
            c = mix(game.col(tint_i % 2), lk["bg"], 0.45)
        pg.circle(cx, cy, d / 2, fill=c, stroke=ink, lw=max(1.0, d * 0.03))
        if space.get("label"):
            pg.box_text(str(space["label"]), cx - d * 0.38, cy - d * 0.3, d * 0.76, d * 0.6, font_for("bold"),
                        d * 0.2, 5, ink_on(c), leading=1.0, most_lines=3,
                        what=f'Space {number}\'s words, "{space["label"]}", don\'t fit: 2 or 3 short words at most.')
        else:
            pg.text(str(number), cx, cy + d * 0.11, font_for("bold"), d * 0.3, mix(ink_on(c), c, 0.35), "center")


def arrow(pg, a, b, ra, rb, colour, lw, bend=0.28):
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    L = math.hypot(dx, dy) or 1
    qx, qy = (ax + bx) / 2 - dy / L * L * bend, (ay + by) / 2 + dx / L * L * bend

    def toward(px, py, tx, ty, r):
        vx, vy = tx - px, ty - py
        n = math.hypot(vx, vy) or 1
        return px + vx / n * r, py + vy / n * r
    sx, sy = toward(ax, ay, qx, qy, ra)
    ex, ey = toward(bx, by, qx, qy, rb + lw * 1.6)
    c1 = (sx + 2 / 3 * (qx - sx), sy + 2 / 3 * (qy - sy))
    c2 = (ex + 2 / 3 * (qx - ex), ey + 2 / 3 * (qy - ey))
    cmds = [("M", sx, sy), ("C", c1[0], c1[1], c2[0], c2[1], ex, ey)]
    pg.path(cmds, stroke=WHITE, lw=lw + 3, cap=1)
    pg.path(cmds, stroke=colour, lw=lw, cap=1)
    ux, uy = ex - c2[0], ey - c2[1]
    n = math.hypot(ux, uy) or 1
    ux, uy = ux / n, uy / n
    hx, hy = ex + ux * lw * 1.6, ey + uy * lw * 1.6
    head = [(hx + ux * lw * 1.2, hy + uy * lw * 1.2), (hx - ux * lw * 1.5 - uy * lw * 1.6, hy - uy * lw * 1.5 + ux * lw * 1.6),
            (hx - ux * lw * 1.5 + uy * lw * 1.6, hy - uy * lw * 1.5 - ux * lw * 1.6)]
    pg.poly(head, fill=colour, stroke=WHITE, lw=1.2)


def track_path(n, ax, ay, aw, ah):
    best = None
    for r in range(1, 10):
        gap = ah / r
        rad = gap / 2
        # the bends bulge out to the edge, so the rows stop short by a space's width: the spaces on
        # a bend stay inside the board
        e, ok = 0.0, True
        for _ in range(3):
            straight = aw - gap - 2 * e
            if straight <= gap * 0.6:
                ok = False
                break
            L = r * straight + (r - 1) * math.pi * rad
            spacing = L / max(1, n - 1)
            size = min(spacing * 0.86, gap * 0.74, 96)
            if r == 1:
                break
            e = size * 0.5 + 3
        if not ok:
            continue
        if best is None or size > best[0] + 0.5:
            best = (size, r, gap, rad, straight, L, spacing, e if r > 1 else 0.0)
    size, r, gap, rad, straight, L, spacing, e = best
    x0, x1 = ax + rad + e, ax + aw - rad - e
    segs = []
    for i in range(r):
        y = ay + rad + i * gap
        if i % 2 == 0:
            segs.append(("line", x0, y, x1, y, straight))
        else:
            segs.append(("line", x1, y, x0, y, straight))
        if i < r - 1:
            if i % 2 == 0:
                segs.append(("arc", x1, y + rad, rad, -90, 90, math.pi * rad))
            else:
                segs.append(("arc", x0, y + rad, rad, 270, 90, math.pi * rad))

    def at(s):
        for sg in segs:
            ln = sg[-1]
            if s <= ln + 1e-6 or sg is segs[-1]:
                t = max(0.0, min(1.0, s / ln))
                if sg[0] == "line":
                    return sg[1] + (sg[3] - sg[1]) * t, sg[2] + (sg[4] - sg[2]) * t
                a = math.radians(sg[4] + (sg[5] - sg[4]) * t)
                return sg[1] + sg[3] * math.cos(a), sg[2] + sg[3] * math.sin(a)
            s -= ln
        return segs[-1][3], segs[-1][4]
    # if the spaces don't need the whole path (a short game), spread them over less of it
    used = min(L, spacing * (n - 1))
    pts = [at(used * k / max(1, n - 1)) for k in range(n)]
    road = [at(used * k / 240) for k in range(241)]
    return pts, road, size


def draw_track(pg, game, W, H):
    pad = 30
    title_h = H * 0.17
    rows = legend_rows(game)
    leg_h = 0 if not rows else H * (0.1 + 0.025 * max(0, len(rows) - 3))
    leg_h = min(leg_h, H * 0.2)
    board_title(pg, game, pad + 10, pad, W - 2 * pad - 20, title_h - 6)
    ax, ay, aw, ah = pad + 6, pad + title_h, W - 2 * pad - 12, H - 2 * pad - title_h - leg_h - (8 if rows else 0)
    n = len(game.spaces)
    pts, road, d = track_path(n, ax, ay, aw, ah)
    if d < 30:
        pg.pdf.problem(f"{n} spaces makes them small on a {game.size} board ({d / MM:.0f} mm). Use \"size\": "
                       f"\"{'big' if game.size != 'big' else 'big'}\", or fewer spaces.")
    lk = game.look
    pg.poly(road, stroke=mix(lk["bg"], lk["ink"], 0.22), lw=d * 0.62, closed=False, join=1)
    pg.poly(road, stroke=mix(lk["bg"], lk["ink"], 0.08), lw=d * 0.46, closed=False, join=1)
    for a, z, _nm in game.jumps:
        col = game.col(3) if z > a else game.col(0)
        arrow(pg, pts[a], pts[z], d / 2, d / 2 * (1.22 if game.spaces[z].get("kind") in ("start", "finish") else 1),
              col, max(3, d * 0.11))
    tint = 0
    for i, (x, y) in enumerate(pts):
        s = game.spaces[i]
        big = s.get("kind") in ("start", "finish")
        space_disc(pg, game, x, y, d * (1.22 if big else 1.0), s, i + 1, tint)
        if not s.get("kind"):
            tint += 1
    if rows:
        draw_legend(pg, game, pad + 14, H - pad - leg_h, W - 2 * pad - 28, leg_h - 6)
    return pts, d


def loop_rects(n, ax, ay, aw, ah):
    c = min(aw, ah) * 0.14
    m = n - 4
    lens = [aw - 2 * c, ah - 2 * c, aw - 2 * c, ah - 2 * c]
    tot = sum(lens)
    counts = [int(m * L / tot) for L in lens]
    rem = sorted(range(4), key=lambda i: -(m * lens[i] / tot - counts[i]))
    for i in rem[:m - sum(counts)]:
        counts[i] += 1
    kb, kl, kt, kr = counts
    rects = [(ax + aw - c, ay + ah - c, c, c, "corner")]
    wb = (aw - 2 * c) / max(1, kb)
    rects += [(ax + aw - c - (j + 1) * wb, ay + ah - c, wb, c, "bottom") for j in range(kb)]
    rects.append((ax, ay + ah - c, c, c, "corner"))
    wl = (ah - 2 * c) / max(1, kl)
    rects += [(ax, ay + ah - c - (j + 1) * wl, c, wl, "left") for j in range(kl)]
    rects.append((ax, ay, c, c, "corner"))
    wt = (aw - 2 * c) / max(1, kt)
    rects += [(ax + c + j * wt, ay, wt, c, "top") for j in range(kt)]
    rects.append((ax + aw - c, ay, c, c, "corner"))
    wr = (ah - 2 * c) / max(1, kr)
    rects += [(ax + aw - c, ay + c + j * wr, c, wr, "right") for j in range(kr)]
    return rects, c


LANE0, LANE = 18.0, 12.0


def round_poly(pts, r):
    """A path through the points, with each corner rounded."""
    cmds = [("M",) + tuple(pts[0])]
    for i in range(1, len(pts) - 1):
        (px, py), (qx, qy), (nx, ny) = pts[i - 1], pts[i], pts[i + 1]
        d1, d2 = math.hypot(qx - px, qy - py) or 1, math.hypot(nx - qx, ny - qy) or 1
        k = min(r, d1 / 2, d2 / 2)
        ax_, ay_ = qx - (qx - px) / d1 * k, qy - (qy - py) / d1 * k
        bx_, by_ = qx + (nx - qx) / d2 * k, qy + (ny - qy) / d2 * k
        cmds.append(("L", ax_, ay_))
        cmds.append(("C", ax_ + (qx - ax_) * 0.55, ay_ + (qy - ay_) * 0.55, bx_ + (qx - bx_) * 0.55,
                     by_ + (qy - by_) * 0.55, bx_, by_))
    cmds.append(("L",) + tuple(pts[-1]))
    return cmds


def loop_arrows(pg, game, rects, inner):
    """The jumps on a loop, run round the inside of the ring in lanes of their own, so they never cross
    the name or the key, and each one points at the edge of its space instead of covering it.
    Returns how many lanes it used."""
    if not game.jumps:
        return 0
    X0, Y0, X1, Y1 = inner
    cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2

    def ends(i, d):
        """Where the arrow touches space i (its inside edge), and where it meets a lane d in."""
        x, y, w, h, side = rects[i]
        x0, y0, x1, y1 = X0 + d, Y0 + d, X1 - d, Y1 - d
        if side == "bottom":
            return (x + w / 2, y), (x + w / 2, y1)
        if side == "top":
            return (x + w / 2, y + h), (x + w / 2, y0)
        if side == "left":
            return (x + w, y + h / 2), (x0, y + h / 2)
        if side == "right":
            return (x, y + h / 2), (x1, y + h / 2)
        ex = x if x + w / 2 > cx else x + w
        ey = y if y + h / 2 > cy else y + h
        return (ex, ey), (x1 if ex == x else x0, y1 if ey == y else y0)

    def ring(d):
        x0, y0, x1, y1 = X0 + d, Y0 + d, X1 - d, Y1 - d
        return [(x1, y1), (x0, y1), (x0, y0), (x1, y0)], 2 * ((x1 - x0) + (y1 - y0))

    def where(pt, d):
        """How far round lane d (from its bottom-right corner, the way the spaces go) a point on it is."""
        (x1, y1), (x0, _), (_, y0), _c = ring(d)[0]
        px, py = pt
        w, h = x1 - x0, y1 - y0
        if abs(py - y1) < 1e-6:
            return x1 - px
        if abs(px - x0) < 1e-6:
            return w + (y1 - py)
        if abs(py - y0) < 1e-6:
            return w + h + (px - x0)
        return 2 * w + h + (py - y0)

    def corner_at(t, d):
        cs, P = ring(d)
        w = cs[0][0] - cs[1][0]
        h = cs[0][1] - cs[2][1]
        return {0.0: cs[0], w: cs[1], w + h: cs[2], 2 * w + h: cs[3]}, P

    plans = []
    for a, z, _nm in game.jumps:
        (sa, la), (sz, lz) = ends(a, LANE0), ends(z, LANE0)
        ta, tz = where(la, LANE0), where(lz, LANE0)
        _cs, P = ring(LANE0)
        fwd = (tz - ta) % P
        go = 1 if fwd <= P - fwd else -1
        span = fwd if go == 1 else P - fwd
        plans.append((a, z, ta / P, span / P, go))
    taken = []
    lane_of = []
    for a, z, t0, sp, go in plans:
        lo, hi = (t0, t0 + sp) if go == 1 else (t0 - sp, t0)
        cells = {int(math.floor(u * 200)) % 200 for u in [lo + (hi - lo) * k / 60 for k in range(61)]}
        cells |= {(c0 + e) % 200 for c0 in list(cells) for e in (-2, -1, 1, 2)}
        j = 0
        while j < len(taken) and taken[j] & cells:
            j += 1
        if j == len(taken):
            taken.append(set())
        taken[j] |= cells
        lane_of.append(j)
    lw = 5
    for (a, z, _t0, _sp, go), j in zip(plans, lane_of):
        d = LANE0 + LANE * j
        (sa, la), (sz, lz) = ends(a, d), ends(z, d)
        ta, tz = where(la, d), where(lz, d)
        cs, P = corner_at(0, d)
        pts = [sa, la]
        span = ((tz - ta) % P) if go == 1 else ((ta - tz) % P)
        for k in sorted(cs, key=lambda c0: ((c0 - ta) % P) if go == 1 else ((ta - c0) % P)):
            off = ((k - ta) % P) if go == 1 else ((ta - k) % P)
            if 1e-6 < off < span - 1e-6:
                pts.append(cs[k])
        pts.append(lz)
        ux, uy = sz[0] - lz[0], sz[1] - lz[1]
        n = math.hypot(ux, uy) or 1
        ux, uy = ux / n, uy / n
        tip = sz
        end = (tip[0] - ux * lw * 2.8, tip[1] - uy * lw * 2.8)
        pts.append(end)
        colour = game.col(3) if z > a else game.col(0)
        cmds = round_poly(pts, 9)
        pg.path(cmds, stroke=WHITE, lw=lw + 3, cap=1)
        pg.path(cmds, stroke=colour, lw=lw, cap=1)
        pg.circle(sa[0], sa[1], lw * 1.15, fill=colour, stroke=WHITE, lw=1.2)
        hx, hy = end[0] + ux * lw * 1.6, end[1] + uy * lw * 1.6
        head = [(hx + ux * lw * 1.2, hy + uy * lw * 1.2),
                (hx - ux * lw * 1.5 - uy * lw * 1.6, hy - uy * lw * 1.5 + ux * lw * 1.6),
                (hx - ux * lw * 1.5 + uy * lw * 1.6, hy - uy * lw * 1.5 - ux * lw * 1.6)]
        pg.poly(head, fill=colour, stroke=WHITE, lw=1.2)
    return len(taken)


def draw_loop(pg, game, W, H):
    pad = 28
    ax, ay, aw, ah = pad, pad, W - 2 * pad, H - 2 * pad
    n = len(game.spaces)
    rects, c = loop_rects(n, ax, ay, aw, ah)
    lk = game.look
    ink = lk["ink"]
    thin = min(r[2] if r[4] in ("top", "bottom") else r[3] for r in rects if r[4] != "corner")
    if thin < 26:
        pg.pdf.problem(f"{n} spaces round a {game.size} board makes them thin ({thin / MM:.0f} mm). Use \"size\": "
                       "\"big\", or fewer spaces.")
    tint = 0
    centres = []
    for i, (x, y, w, h, side) in enumerate(rects):
        s = game.spaces[i]
        kind = s.get("kind")
        if kind:
            v = game.kinds.get(kind, {"_rgb": game.col(1), "icon": "star", "name": kind})
            col = v["_rgb"]
            pg.rect(x, y, w, h, fill=mix(col, WHITE, 0.82) if lk["style"] not in ("spooky", "sleek", "roast")
                    else mix(col, lk["bg"], 0.6), stroke=ink, lw=1.4)
            band = c * 0.24
            bx, by, bw, bh = {"bottom": (x, y, w, band), "top": (x, y + h - band, w, band),
                              "left": (x + w - band, y, band, h), "right": (x, y, band, h),
                              "corner": (x, y, w, h)}[side]
            if side != "corner":
                pg.rect(bx, by, bw, bh, fill=col)
                ix = x + (w - (band if side in ("left", "right") else 0)) / 2 + (band if side == "right" else 0)
                iy = y + (h - (band if side in ("top", "bottom") else 0)) / 2 + (band if side == "bottom" else 0)
            else:
                pg.rect(x + 4, y + 4, w - 8, h - 8, fill=col, r=6)
                ix, iy = x + w / 2, y + h / 2
            on = ink_on(col) if side == "corner" else ink_on(pg_fill(lk, col))
            short = min(w, h) - (band if side != "corner" else 0)
            draw_icon(pg, v.get("icon") or "star", ix, iy - short * 0.16, short * 0.36,
                      ink_on(col) if side == "corner" else col)
            label = str(s.get("label") or v.get("name") or "")
            fw = (w if side in ("top", "bottom", "corner") else w - band) * 0.88
            size, lines, ok = fit_lines(font_for("heavy"), label, fw, short * 0.3, short * 0.15, 5, 1.0, 2)
            if ok:
                pg.lines(lines, ix, iy + short * 0.08, font_for("heavy"), size, on if side == "corner" else ink,
                         "center", 1.0)
            centres.append((ix, iy))
        else:
            fill = mix(game.col(tint % 2), WHITE, 0.7) if lk["style"] not in ("spooky", "sleek", "roast") \
                else mix(game.col(tint % 2), lk["bg"], 0.55)
            pg.rect(x, y, w, h, fill=fill, stroke=ink, lw=1.4)
            tint += 1
            if s.get("label"):
                pg.box_text(str(s["label"]), x + 3, y + 3, w - 6, h - 6, font_for("bold"), min(w, h) * 0.2, 5,
                            ink_on(fill), leading=1.0, most_lines=3,
                            what=f'Space {i + 1}\'s words, "{s["label"]}", don\'t fit: 2 or 3 short words.')
            else:
                pg.text(str(i + 1), x + w / 2, y + h / 2 + min(w, h) * 0.1, font_for("bold"), min(w, h) * 0.26,
                        mix(ink_on(fill), fill, 0.4), "center")
            centres.append((x + w / 2, y + h / 2))
    lanes = loop_arrows(pg, game, rects, (ax + c, ay + c, ax + aw - c, ay + ah - c))
    # the middle: the name, the draw piles and the key, inside the lanes the arrows run in
    inset = 16 if not lanes else LANE0 + LANE * (lanes - 1) + 16
    mx, my, mw, mh = ax + c + inset, ay + c + inset, aw - 2 * c - 2 * inset, ah - 2 * c - 2 * inset
    pg.rect(mx - 6, my - 6, mw + 12, mh + 12, stroke=mix(lk["bg"], ink, 0.3), lw=1, r=12)
    th = mh * 0.3
    board_title(pg, game, mx, my, mw, th)
    piles = game.decks[:3]
    pile_h = min(mh * 0.42, CARD_H * 0.62)
    pile_w = pile_h * CARD_W / CARD_H
    if piles:
        gapx = 18
        tot = len(piles) * pile_w + (len(piles) - 1) * gapx
        px = mx + (mw - tot) / 2
        for d in piles:
            col = hexrgb(d.get("colour"), game.col(1))
            pg.rect(px, my + th + 6, pile_w, pile_h, fill=mix(col, lk["bg"], 0.75), stroke=col, lw=2,
                    r=8, dash=[6, 4])
            draw_icon(pg, d.get("icon") or "card", px + pile_w / 2, my + th + 6 + pile_h * 0.38, pile_w * 0.42, col)
            pg.box_text(str(d.get("name") or ""), px + 6, my + th + 6 + pile_h * 0.62, pile_w - 12, pile_h * 0.32,
                        font_for("heavy"), 16, 6, mix(col, BLACK, 0.2) if lum(lk["bg"]) > 0.5 else col, leading=1.0,
                        most_lines=2)
            px += pile_w + gapx
    ly = my + th + (pile_h + 16 if piles else 0)
    if legend_rows(game):
        draw_legend(pg, game, mx + 8, ly, mw - 16, my + mh - ly, most_cols=2)
    return centres


def pg_fill(lk, col):
    return mix(col, WHITE, 0.82) if lk["style"] not in ("spooky", "sleek", "roast") else mix(col, lk["bg"], 0.6)


def draw_grid(pg, game, W, H):
    pad = 30
    lk = game.look
    ink = lk["ink"]
    rows = legend_rows(game)
    title_h = H * 0.15
    board_title(pg, game, pad + 10, pad, W - 2 * pad - 20, title_h - 6)
    side = W > H * 1.2 and rows
    leg_w = (W - 2 * pad) * 0.3 if side else 0
    leg_h = 0 if side or not rows else H * 0.14
    ax, ay = pad + 10, pad + title_h
    aw, ah = W - 2 * pad - 20 - leg_w, H - 2 * pad - title_h - leg_h
    cell = min(aw / (game.cols + 0.7), ah / (game.rows + 0.7))
    gx = ax + (aw - cell * game.cols) / 2 + cell * 0.35
    gy = ay + (ah - cell * game.rows) / 2 + cell * 0.35
    lab = font_for("bold")
    for c in range(game.cols):
        pg.text(chr(65 + c), gx + (c + 0.5) * cell, gy - cell * 0.12, lab, cell * 0.28, ink, "center")
    for r in range(game.rows):
        pg.text(str(r + 1), gx - cell * 0.2, gy + (r + 0.5) * cell + cell * 0.1, lab, cell * 0.28, ink, "right")
    dark = lk["style"] in ("spooky", "sleek", "roast")
    for r in range(game.rows):
        for c in range(game.cols):
            name = f"{chr(65 + c)}{r + 1}"
            x, y = gx + c * cell, gy + r * cell
            if name in game.blocked:
                pg.rect(x, y, cell, cell, fill=mix(ink, lk["bg"], 0.15))
                continue
            sp = game.cells.get(name)
            base = mix(game.col((r + c) % 2), lk["bg"] if dark else WHITE, 0.55 if dark else 0.78)
            pg.rect(x, y, cell, cell, fill=base)
            if sp and sp.get("kind"):
                v = game.kinds.get(sp["kind"], {"_rgb": game.col(1), "icon": "star"})
                pg.rect(x + cell * 0.08, y + cell * 0.08, cell * 0.84, cell * 0.84, fill=v["_rgb"], r=cell * 0.12)
                draw_icon(pg, v.get("icon") or "star", x + cell / 2, y + cell / 2, cell * 0.5, ink_on(v["_rgb"]))
    pg.rect(gx, gy, cell * game.cols, cell * game.rows, stroke=ink, lw=2.4)
    for c in range(1, game.cols):
        pg.line(gx + c * cell, gy, gx + c * cell, gy + cell * game.rows, mix(ink, lk["bg"], 0.5), 0.8)
    for r in range(1, game.rows):
        pg.line(gx, gy + r * cell, gx + cell * game.cols, gy + r * cell, mix(ink, lk["bg"], 0.5), 0.8)
    if cell < 24:
        pg.pdf.problem(f"A {game.cols}x{game.rows} grid makes the squares small ({cell / MM:.0f} mm). Use a bigger "
                       "board or fewer squares.")
    if rows:
        if side:
            draw_legend(pg, game, W - pad - leg_w, ay + 10, leg_w - 14, ah - 20, most_cols=1)
        else:
            draw_legend(pg, game, pad + 14, H - pad - leg_h, W - 2 * pad - 28, leg_h - 6)


def draw_map(pg, game, W, H):
    pad = 30
    lk = game.look
    ink = lk["ink"]
    rows = legend_rows(game)
    title_h = H * 0.15
    board_title(pg, game, pad + 10, pad, W - 2 * pad - 20, title_h - 6)
    leg_h = H * 0.13 if rows else 0
    ax, ay, aw, ah = pad + 40, pad + title_h + 30, W - 2 * pad - 80, H - 2 * pad - title_h - leg_h - 70
    r = min(aw, ah) * 0.07
    pos = {p["name"]: (ax + p["x"] * aw, ay + p["y"] * ah) for p in game.places}
    for a, b in game.paths:
        (x1, y1), (x2, y2) = pos[a], pos[b]
        pg.line(x1, y1, x2, y2, mix(lk["bg"], ink, 0.3), r * 0.42)
        pg.line(x1, y1, x2, y2, mix(lk["bg"], ink, 0.08), r * 0.3)
        pg.line(x1, y1, x2, y2, mix(lk["bg"], ink, 0.45), max(1.0, r * 0.05), dash=[r * 0.2, r * 0.2])
    for i, p in enumerate(game.places):
        x, y = pos[p["name"]]
        kind = p.get("kind")
        if kind:
            v = game.kinds.get(kind, {"_rgb": game.col(1), "icon": "star"})
            col = v["_rgb"]
            icon = p.get("icon") or v.get("icon") or "star"
        else:
            col = mix(game.col(i % 2), WHITE, 0.5)
            icon = p.get("icon") or "pin"
        pg.circle(x, y, r, fill=col, stroke=ink, lw=2)
        draw_icon(pg, icon, x, y, r * 1.1, ink_on(col))
        lw_ = r * 3.2
        size, lines, ok = fit_lines(font_for("heavy"), str(p["name"]), lw_, r * 0.85, r * 0.42, 6, 1.0, 2)
        if not ok:
            pg.pdf.problem(f'The place "{p["name"]}": its name doesn\'t fit under it. Keep place names short.')
        tw = max(measure(font_for("heavy"), ln, size) for ln in lines) + 8
        th = len(lines) * size + 4
        pg.rect(x - tw / 2, y + r + 3, tw, th, fill=lk["bg"], r=4)
        pg.lines(lines, x, y + r + 4, font_for("heavy"), size, ink, "center", 1.0)
    if rows:
        draw_legend(pg, game, pad + 14, H - pad - leg_h, W - 2 * pad - 28, leg_h - 6)


def board_form(pdf, game):
    W, H, tiles = board_canvas(game)
    f = pdf.form("board", W, H)
    board_background(f, game, W, H)
    {"track": draw_track, "loop": draw_loop, "grid": draw_grid, "map": draw_map}[game.layout](f, game, W, H)
    return f, W, H, tiles


def board_pages(pdf, game, foot):
    """The board, cut over 1, 2 or 4 pages, with a page that shows how they go together."""
    f, W, H, tiles = board_form(pdf, game)
    m = 0.25 * 72
    pages = []
    if len(tiles) > 1:
        pw, ph = PAPER[game.paper]
        land = W > H
        pgw, pgh = (ph, pw) if land else (pw, ph)
        pg = pdf.page(pgw, pgh, "board")
        s = min((pgw - 80) / W, (pgh - 190) / H)
        ox, oy = (pgw - W * s) / 2, 120
        pg.text("The board", 40, 62, game.look["display_font"], 26, PAPER_INK)
        pg.text(f"{len(tiles)} pages. Cut the white edge off where the pages meet (the dotted lines), line them "
                "up, and tape them together on the back.", 40, 84, font_for("body"), 10.5, PAPER_INK)
        pg.text("Glue it to a cereal box or card to make it stiff. Print at 100% (Actual size).", 40, 99,
                font_for("body"), 10.5, PAPER_INK)
        pg.save()
        pg.shift(ox, oy, s, content_h=H)
        pg.use_form(f)
        pg.restore()
        for k, (_pw, _ph, rx, ry, rw, rh, label) in enumerate(tiles):
            pg.rect(ox + rx * s, oy + ry * s, rw * s, rh * s, stroke=(0.1, 0.1, 0.1), lw=1.2, dash=[5, 3])
            cx, cy = ox + (rx + rw / 2) * s, oy + (ry + rh / 2) * s
            pg.circle(cx, cy, 16, fill=WHITE, stroke=(0.1, 0.1, 0.1), lw=1.2)
            pg.text(str(k + 1), cx, cy + 6, font_for("heavy"), 17, (0.1, 0.1, 0.1), "center")
        pages.append(pg)
    for k, (pw, ph, rx, ry, rw, rh, label) in enumerate(tiles):
        pg = pdf.page(pw, ph, "board")
        pg.save()
        pg.clip(rrect(m, m, rw, rh))
        pg.shift(m - rx, m - ry, 1.0, content_h=H)
        pg.use_form(f)
        pg.restore()
        if len(tiles) > 1:
            grey = (0.35, 0.35, 0.38)
            small = font_for("bold")
            pg.text(f"Board {k + 1} of {len(tiles)} ({label})", m, m - 5, small, 7, grey)
            joins = []
            if rx > 0:
                joins.append("left")
            if rx + rw < W - 1:
                joins.append("right")
            if ry > 0:
                joins.append("top")
            if ry + rh < H - 1:
                joins.append("bottom")
            for side in joins:
                if side in ("left", "right"):
                    x = m if side == "left" else m + rw
                    pg.line(x, 2, x, ph - 2, (0.15, 0.15, 0.15), 0.6, dash=[3, 2])
                else:
                    y = m if side == "top" else m + rh
                    pg.line(2, y, pw - 2, y, (0.15, 0.15, 0.15), 0.6, dash=[3, 2])
            pg.text("Cut the white edge off along the dotted lines, then tape to the next page.",
                    pw - m, ph - 6, font_for("body"), 6.5, grey, align="right")
        pages.append(pg)
    return pages


# ---------------------------------------------------------------- the cover, and how to print it

def badge(pg, x, y, text, col, size=11):
    f = font_for("heavy")
    w = measure(f, text, size) + size * 1.6
    h = size * 2.0
    pg.rect(x, y, w, h, fill=col, r=h / 2)
    pg.text(text, x + w / 2, y + h * 0.66, f, size, ink_on(col), "center")
    return w


def cover_page(pdf, game):
    pw, ph = PAPER[game.paper]
    pg = pdf.page(pw, ph, "cover")
    lk = game.look
    pg.rect(0, 0, pw, ph, fill=lk["bg"])
    pg.save()
    pg.alpha(0.09)
    icons = []
    if game.kind == "board":
        icons = [d.get("icon") for d in game.decks if d.get("icon")] + \
                [game.kinds[k].get("icon") for k in game.used_kinds if k not in ("start", "finish")]
    icons = [i for i in icons if i] or (["flame", "laugh", "mic", "eye"] if game.kind == "roast" else ["star"])
    step = 54
    k = 0
    for r in range(int(ph / step) + 1):
        for c in range(int(pw / step) + 1):
            draw_icon(pg, icons[k % len(icons)], c * step + (step / 2 if r % 2 else 0), r * step + 20, 22, lk["ink"])
            k += 1
    pg.restore()
    m = 42
    pg.rect(m - 14, m - 14, pw - 2 * m + 28, ph - 2 * m + 28, stroke=lk["ink"], lw=3, r=18)
    pg.box_text(game.name, m, m + 10, pw - 2 * m, 150, lk["display_font"], 84, 20, lk["ink"], most_lines=2,
                leading=1.0)
    if game.tagline:
        pg.box_text(game.tagline, m, m + 166, pw - 2 * m, 40, font_for("bold"), 22, 9, mix(lk["ink"], lk["bg"], 0.2),
                    most_lines=2, leading=1.05)
    art = game.art("cover")
    box = (m + 20, m + 222, pw - 2 * m - 40, ph - 2 * m - 222 - 110)
    if art:
        pg.rect(box[0] - 4, box[1] - 4, box[2] + 8, box[3] + 8, fill=lk["ink"], r=14)
        pg.image(art, *box, round_r=10)
    else:
        cx, cy = pw / 2, box[1] + box[3] / 2
        R = min(box[2], box[3]) * 0.3
        main = icons[0]
        for i, ic in enumerate(icons[1:7]):
            a = -math.pi / 2 + i * 2 * math.pi / max(1, min(6, len(icons) - 1))
            px, py = cx + math.cos(a) * R * 1.28, cy + math.sin(a) * R * 1.28
            col = game.col(i + 1)
            pg.circle(px, py, R * 0.3, fill=col, stroke=lk["ink"], lw=2.5)
            draw_icon(pg, ic, px, py, R * 0.36, ink_on(col))
        pg.circle(cx, cy, R, fill=game.col(0), stroke=lk["ink"], lw=4)
        pg.circle(cx, cy, R * 0.88, stroke=WHITE, lw=2)
        draw_icon(pg, main, cx, cy, R * 1.1, ink_on(game.col(0)))
    y = ph - m - 78
    if game.kind == "board":
        bits = [f"{game.lo}-{game.hi} players" if game.lo != game.hi else f"{game.lo} players"]
        if game.raw.get("minutes"):
            bits.append(f"{game.raw['minutes']} minutes")
        if game.raw.get("ages"):
            bits.append(f"Ages {str(game.raw['ages']).replace('Ages', '').strip()}")
    else:
        ages = str(game.raw.get("ages") or "18+").replace("Ages", "").strip()
        bits = [f"{game.roast_total()} cards", f"{len(game.people)} people", f"Ages {ages}"]
    widths = [measure(font_for("heavy"), b, 13) + 13 * 1.6 for b in bits]
    x = (pw - sum(widths) - 12 * (len(bits) - 1)) / 2
    for i, b in enumerate(bits):
        x += badge(pg, x, y, b, game.col(i + 1), 13) + 12
    pg.text("Made with the Board Game skill", pw / 2, ph - m - 18, font_for("bold"), 9,
            mix(lk["ink"], lk["bg"], 0.35), "center")
    return pg


def howto_page(pdf, game):
    pw, ph = PAPER[game.paper]
    return pdf.page(pw, ph, "how to print")


def fill_howto(pg, game, plan, backs):
    """The 'print it, cut it, play it' page, filled in once every page has its number."""
    pw, ph = pg.w, pg.h
    m = 48
    ink = PAPER_INK
    disp, body, bold = game.look["display_font"], font_for("body"), font_for("bold")
    acc = game.accent
    pg.text("Print it, cut it, play it", m, m + 30, disp, 30, acc)
    pg.text("Everything's in this one file. Print it at 100% (\"Actual size\", not \"Fit to page\").", m, m + 54,
            body, 11, ink)
    y = m + 84
    pg.text("What to print", m, y, bold, 14, ink)
    y += 10
    for name, first, last, advice in plan:
        rng = f"Page {first}" if first == last else f"Pages {first}-{last}"
        size, lines, _ok = fit_lines(body, advice, pw - 2 * m - 232, 44, 9.5, 7.5)
        h = max(30, len(lines) * size * 1.22 + 14)
        pg.rect(m, y + 4, pw - 2 * m, h, fill=mix(acc, WHITE, 0.9), r=6)
        mid = y + 4 + h / 2
        pg.text(rng, m + 10, mid + 3.8, bold, 10.5, acc)
        pg.text(name, m + 92, mid + 3.8, bold, 10.5, ink)
        pg.lines(lines, m + 220, mid - len(lines) * size * 1.22 / 2, body, size, ink, "left", 1.22)
        y += h + 4
    y += 18
    steps = []
    if game.kind == "board":
        if any(p[0] == "The board" for p in plan):
            steps.append(("The board", "Trim the white edge where the pages meet, line them up and tape them on "
                                       "the back. Glue it onto a flattened cereal box to make it stiff."))
        if game.decks:
            steps.append(("The cards", "Cut along the light lines. A paper trimmer does a whole row at once. "
                                       "For cards that feel real, slide each one into a card sleeve in front of "
                                       "an old playing card."))
        if game.pawns:
            steps.append(("The pawns", "Cut each strip out and fold it in the middle with the pictures "
                                       "outside. Glue the two halves together, then fold the pale ends out "
                                       "opposite ways so it stands up."))
        if game.tokens:
            steps.append(("The tokens", "Cut round the circles. Coins or buttons work too."))
        if game.print_die:
            steps.append(("The die", "Cut round the outside, fold every line, and glue the grey tabs inside. "
                                     "Or use any die you've got."))
    else:
        steps.append(("The cards", "Cut along the light lines. A paper trimmer does a whole row at once. Card "
                                   "sleeves with an old playing card behind each one make them feel real."))
    if backs:
        steps.append(("The backs", "Two-sided printer: print the card pages two-sided (\"flip on long edge\") and "
                                   "every card gets its back. One-sided printer? Print just the fronts: plain "
                                   "white backs work fine."))
    pg.text("How to make it", m, y, bold, 14, ink)
    y += 12
    for i, (t, d) in enumerate(steps, 1):
        pg.circle(m + 10, y + 14, 10, fill=acc)
        pg.text(str(i), m + 10, y + 18.5, font_for("heavy"), 11, ink_on(acc), "center")
        pg.text(t, m + 28, y + 18, bold, 11, ink)
        size, lines, _ok = fit_lines(body, d, pw - 2 * m - 28, 44, 10, 7.5)
        pg.lines(lines, m + 28, y + 23, body, size, ink, "left", 1.2)
        y += 26 + len(lines) * size * 1.2
    y += 14
    pg.text("You'll need", m, y, bold, 14, ink)
    y += 8
    need = "Scissors (or a paper trimmer), a glue stick and tape. Thick paper or card stock (about 200 g/m², " \
           "110 lb) makes the cards and pieces sturdy, but plain paper works."
    size, lines, _ok = fit_lines(body, need, pw - 2 * m, 60, 10.5, 7.5)
    pg.lines(lines, m, y + 4, body, size, ink, "left", 1.25)


# ---------------------------------------------------------------- the rules

class Flow:
    """Text that flows down two columns and onto more pages."""

    def __init__(self, pdf, game, title, size=10.2):
        self.pdf, self.game, self.title = pdf, game, title
        self.pw, self.ph = PAPER[game.paper]
        self.m, self.gap = 42, 20
        self.cw = (self.pw - 2 * self.m - self.gap) / 2
        self.pages = []
        self.size = size
        self.ink = PAPER_INK
        self.new_page()

    def new_page(self):
        pg = self.pdf.page(self.pw, self.ph, "rules")
        self.pages.append(pg)
        self.page = pg
        self.col = 0
        top = self.m
        if len(self.pages) == 1:
            top = self.header(pg)
        self.top = top
        self.y = top

    def header(self, pg):
        g, lk = self.game, self.game.look
        acc = g.accent
        pg.rect(0, 0, self.pw, 118, fill=lk["bg"])
        pg.text("How to play", self.m, 46, font_for("bold"), 13, mix(lk["ink"], lk["bg"], 0.2))
        pg.box_text(g.name, self.m, 52, self.pw - 2 * self.m - 150, 52, lk["display_font"], 40, 14, lk["ink"],
                    align="left", most_lines=1)
        mins = self.title
        bx = self.pw - self.m - 130
        pg.rect(bx, 34, 130, 58, fill=acc, r=12)
        pg.text("Learn it in", bx + 65, 55, font_for("bold"), 10, ink_on(acc), "center")
        pg.text(mins, bx + 65, 80, font_for("heavy"), 19, ink_on(acc), "center")
        return 140

    def x(self):
        return self.m + self.col * (self.cw + self.gap)

    def room(self, h):
        if self.y + h > self.ph - self.m - 10:
            if self.col == 0:
                self.col = 1
                self.y = self.top
            else:
                self.new_page()

    def heading(self, text, icon=None, need=0.0):
        # a heading never sits alone at the bottom of a column: it moves on with what comes after it
        self.room(30 + max(need, self.size * 2.6))
        acc = self.game.accent
        self.y += 6
        x = self.x()
        if icon:
            self.page.circle(x + 9, self.y + 8, 9, fill=acc)
            draw_icon(self.page, icon, x + 9, self.y + 8, 11, WHITE)
            x += 24
        self.page.text(text, x, self.y + 14, self.game.look["display_font"], 15, acc)
        self.y += 24

    def para(self, segs, indent=0.0, after=5.0, size=None):
        size = size or self.size
        lines = rich_lines(segs, size, self.cw - indent)
        for ln in lines:
            self.room(size * 1.3)
            draw_rich(self.page, ln, self.x() + indent, self.y + size * 0.9, size, self.ink)
            self.y += size * 1.3
        self.y += after

    def numbered(self, items):
        for i, it in enumerate(items, 1):
            self.room(self.size * 2.7)
            acc = self.game.accent
            self.page.circle(self.x() + 7, self.y + self.size * 0.55, 7.2, fill=acc)
            self.page.text(str(i), self.x() + 7, self.y + self.size * 0.55 + 3.3, font_for("heavy"), 8.5,
                           ink_on(acc), "center")
            self.para(it if isinstance(it, list) else [(str(it), "body")], indent=20, after=3)
        self.y += 3

    def chips(self, rows):
        for col, icon, name, does in rows:
            self.room(self.size * 2.8)
            y0 = self.y
            self.page.circle(self.x() + 9, y0 + 8, 9, fill=col)
            draw_icon(self.page, icon, self.x() + 9, y0 + 8, 11, ink_on(col))
            lead = name if name[-1:] in "!?.:" else name + ":"
            self.para([(lead + " ", "bold"), (does, "body")] if does else [(name, "bold")], indent=24, after=3)
            self.y = max(self.y, y0 + 22)
        self.y += 3

    def bullets(self, items):
        for t in items:
            self.room(self.size * 1.4)
            self.page.text("•", self.x() + 2, self.y + self.size * 0.9, font_for("bold"), self.size, self.ink)
            self.para([(t, "body")], indent=13, after=3)
        self.y += 3

    def box_lines(self, items):
        size = self.size * 0.96
        lines = [rich_lines([(("• " if len(items) > 1 else "") + t, "body")], size, self.cw - 24) for t in items]
        return size, lines, 34 + sum(len(ls) for ls in lines) * size * 1.3 + 8

    def first_height(self, kind, c):
        """How much room the start of a block needs, so its heading can go along with it."""
        s = self.size
        if kind == "para":
            return s * 1.3 * min(2, len(rich_lines(c, s, self.cw)))
        if kind in ("numbered", "bullets") and c:
            ind = 20 if kind == "numbered" else 13
            n = len(rich_lines([(str(c[0]), "body")], s, self.cw - ind))
            return max(s * (2.7 if kind == "numbered" else 1.4), s * 1.3 * min(2, n))
        if kind == "chips" and c:
            _col, _icon, name, does = c[0]
            n = len(rich_lines([(name + " ", "bold"), (does, "body")], s, self.cw - 24))
            return max(22.0, s * 1.3 * min(2, n)) + 3
        if kind == "box":
            return self.box_lines(c[1])[2] + 6
        return s * 2.6

    def used(self):
        """How full the last page is, from 0 to 2 (two columns)."""
        h = self.ph - self.m - 10 - self.top
        return self.col + (self.y - self.top) / max(1.0, h)

    def box(self, title, items):
        size, lines, h = self.box_lines(items)
        self.room(h + 6)
        acc = self.game.accent
        x = self.x()
        self.page.rect(x, self.y, self.cw, h, fill=mix(acc, WHITE, 0.88), stroke=acc, lw=1.4, r=10)
        self.page.text(title, x + 12, self.y + 22, font_for("heavy"), 11.5, acc)
        yy = self.y + 34
        for ls in lines:
            for ln in ls:
                draw_rich(self.page, ln, x + 12, yy + size * 0.9, size, self.ink)
                yy += size * 1.3
        self.y += h + 10


def rich_lines(segs, size, max_w):
    """Words in two weights (body and bold), wrapped to a width: lines of (word, font) pairs."""
    fonts = {"body": font_for("body"), "bold": font_for("bold")}
    words = []
    for text, role in segs:
        f = fonts.get(role, fonts["body"])
        for w in str(text).split():
            words.append((w, f))
    lines, cur, cw = [], [], 0.0
    space = measure(fonts["body"], " ", size)
    for w, f in words:
        ww = measure(f, w, size)
        add = ww + (space if cur else 0)
        if cur and cw + add > max_w:
            lines.append(cur)
            cur, cw = [], 0.0
            add = ww
        cur.append((w, f))
        cw += add
    if cur:
        lines.append(cur)
    return lines


def draw_rich(pg, line, x, base, size, colour):
    space = measure(font_for("body"), " ", size)
    for w, f in line:
        x += pg.text(w, x, base, f, size, colour) + space


def chain_line(game):
    """What happens when a space, an arrow or a card moves you: you do what the new space says too.
    The playtest plays it that way, so the rules say so."""
    if game.layout not in ("track", "loop"):
        return ""
    how = []
    if any(game.kinds[k].get("move") for k in game.used_kinds):
        how.append("a space")
    if game.jumps:
        how.append("an arrow")
    if any(c.get("move") or c.get("to") is not None for d in game.decks for c in d["cards"]):
        how.append("a card")
    if not how:
        return ""
    by = how[0] if len(how) == 1 else ", ".join(how[:-1]) + " or " + how[-1]
    return f"Moved by {by}? Do what the space you end up on says too."


def rules_blocks(game):
    """The rules, in order, as (kind, content) blocks. Also used to count the words."""
    r = game.rules
    out = []
    intro = str(r.get("intro") or "").strip()
    if intro:
        out.append(("para", [(intro, "body")]))
    if game.goal:
        out.append(("heading", ("The goal", "trophy")))
        out.append(("para", [(game.goal, "bold")]))
    comps = []
    if game.layout != "none":
        comps.append("the board")
    for d in game.decks:
        comps.append(f"{sum(c['count'] for c in d['cards'])} {d['name']}")
    if game.pawns:
        comps.append(f"{len(game.pawns)} pawns")
    for t in game.tokens:
        comps.append(f"{t['count']} {t.get('name') or 'tokens'}")
    if game.dice:
        comps.append("a die" if game.dice == 1 else f"{game.dice} dice")
    out.append(("heading", ("What's in the box", "gift")))
    out.append(("para", [("You get " + listing(comps) + ".", "body")]))
    setup = [str(s) for s in r.get("setup") or [] if str(s).strip()]
    if setup:
        out.append(("heading", ("Set up", "check")))
        out.append(("numbered", setup))
    turn = [str(s) for s in r.get("turn") or [] if str(s).strip()]
    if turn:
        out.append(("heading", ("On your turn", "die" if game.dice else "arrow")))
        out.append(("numbered", turn))
    rows = legend_rows(game)
    if rows:
        out.append(("heading", ("The spaces", "star")))
        out.append(("chips", rows))
    deck_rows = [(hexrgb(d.get("colour"), game.col(1)), d.get("icon") or "card", d["name"], str(d.get("how") or ""))
                 for d in game.decks]
    if deck_rows:
        out.append(("heading", ("The cards", "card")))
        out.append(("chips", deck_rows))
    end = str(r.get("end") or "").strip()
    if end:
        out.append(("heading", ("Winning", "crown")))
        out.append(("para", [(end, "body")]))
    more = [str(s) for s in r.get("more") or [] if str(s).strip()]
    chain = chain_line(game)
    if chain and not any("end up on" in m.lower() or "new space" in m.lower() for m in more):
        more.append(chain)
    if more:
        out.append(("heading", ("Good to know", "question")))
        out.append(("bullets", more))
    ex = str(r.get("example") or "").strip()
    if ex:
        out.append(("heading", ("A turn, for example", "eye")))
        out.append(("para", [(ex, "body")]))
    teach = str(r.get("teach") or "").strip()
    quick = [str(s) for s in r.get("quick") or [] if str(s).strip()]
    if quick:
        out.append(("box", ("Quick reference", quick)))
    if teach:
        out.append(("box", ("Read this out to teach it", [teach])))
    return out


def rules_words(game):
    n = 0
    for kind, c in rules_blocks(game):
        if kind == "para":
            n += sum(words(t) for t, _r in c)
        elif kind in ("numbered", "bullets"):
            n += sum(words(t) for t in c)
        elif kind == "chips":
            n += sum(words(nm) + words(d) for _c, _i, nm, d in c)
        elif kind == "box":
            n += sum(words(t) for t in c[1])
        elif kind == "heading":
            n += words(c[0])
    return n


def reading_minutes(n):
    return max(1, math.ceil(n / 200))


def learn_minutes(n):
    """What the rules page promises: the time to read them, plus a minute to try a turn."""
    return min(5, reading_minutes(n) + 1)


def rules_pages(pdf, game):
    # when the last page would hold only a few lines, set the rules a little smaller so they fit on fewer
    size = 10.2
    trial = rules_flow(PDF(dry=True), game, size)
    if len(trial.pages) > 1 and trial.used() < 0.45:
        for s in (9.8, 9.4, 9.0, 8.7):
            if len(rules_flow(PDF(dry=True), game, s).pages) < len(trial.pages):
                size = s
                break
    return rules_flow(pdf, game, size).pages


def rules_flow(pdf, game, size):
    n = rules_words(game)
    fl = Flow(pdf, game, f"{learn_minutes(n)} minutes", size)
    blocks = rules_blocks(game)
    for i, (kind, c) in enumerate(blocks):
        if kind == "para":
            fl.para(c)
        elif kind == "heading":
            nxt = blocks[i + 1] if i + 1 < len(blocks) else None
            fl.heading(*c, need=fl.first_height(*nxt) if nxt else 0.0)
        elif kind == "numbered":
            fl.numbered(c)
        elif kind == "bullets":
            fl.bullets(c)
        elif kind == "chips":
            fl.chips(c)
        elif kind == "box":
            fl.box(*c)
    return fl


# ---------------------------------------------------------------- the roast deck

ROAST_TYPES = {
    "story": {"head": "STORY TIME", "icon": "mic", "c": 0, "named": True,
              "foot": "60 seconds. Tell the whole story, then keep this card.",
              "about": "The person named tells the whole story, in 60 seconds. Then they keep the card."},
    "guess": {"head": "WHO DID IT?", "icon": "eye", "c": 1, "named": False, "answer": "IT WAS",
              "foot": "On three, everyone points. The answer's upside down: whoever did it keeps this.",
              "about": "On three, everyone points at who did it. The answer's upside down at the bottom. "
                       "Whoever did it keeps the card."},
    "quote": {"head": "WHO SAID IT?", "icon": "quote", "c": 2, "named": False, "answer": "SAID BY",
              "foot": "On three, everyone points. The answer's upside down: whoever said it keeps this.",
              "about": "On three, everyone points at who said it. The answer's upside down. Whoever said it "
                       "keeps the card."},
    "roast": {"head": "ROAST", "icon": "flame", "c": 3, "named": True,
              "foot": "Everyone gets 15 seconds. Pick the best one, then keep this card.",
              "about": "Everyone gets 15 seconds to roast the person named. They pick the best one, then keep "
                       "the card."},
    "defend": {"head": "DEFEND YOURSELF", "icon": "shield", "c": 4, "named": True,
               "foot": "30 seconds to explain. Then everyone votes: guilty or not. Keep it either way.",
               "about": "The person named gets 30 seconds to explain themselves. Everyone votes guilty or not "
                        "guilty. They keep the card either way."},
    "vote": {"head": "MOST LIKELY", "icon": "target", "c": 5, "named": False, "answer": "TRUE STORY",
             "foot": "On three, everyone points. Most fingers keeps it.",
             "about": "On three, everyone points at who's most likely. Most fingers keeps the card. The true "
                      "story's upside down at the bottom."},
}
def roast_rules(game):
    v = game.veto_total()
    counts = {p["_vetoes"] for p in game.people}
    out = []
    if v:
        if len(counts) == 1:
            n = counts.pop()
            hand = f"Give everyone their Not Tonight card{'s' if n > 1 else ''} (their name's on it)."
        else:
            hand = "Give everyone their Not Tonight cards (their name's on them)."
        out.append(hand + (" Put Best Sport aside." if game.crown else "") + " Shuffle the rest into a pile.")
    else:
        out.append(("Put Best Sport aside. " if game.crown else "") + "Shuffle the cards into a pile.")
    out += ["Whoever has the most to hide goes first. Draw a card and read it out loud, word for word.",
            "Do what it says. Every card says who keeps it. Then the next person draws."]
    if v:
        out.append("A card about you that you'd rather not? Play Not Tonight to skip it. No questions asked.")
    out.append("When the pile runs out, whoever kept the most cards wins" + (" Best Sport." if game.crown else "."))
    return out


def roast_card(page, x, y, game, c, w=CARD_W, h=CARD_H):
    t = ROAST_TYPES[c["type"]]
    col = game.col(t["c"])
    m = card_frame(page, x, y, w, h, col)
    on = ink_on(col)
    disp, body, bold = game.look["display_font"], font_for("body"), font_for("bold")
    head = 11.5 * MM
    page.box_text(t["head"], x + m + 3 * MM, y + m + 1 * MM, w - 2 * m - 13 * MM, head - 1.5 * MM, disp, 16, 8, on,
                  align="left", most_lines=1)
    draw_icon(page, t["icon"], x + w - m - 6 * MM, y + m + head / 2 + 0.3 * MM, 6.5 * MM, on)
    px, py = x + m + 2 * MM, y + m + head
    pw, ph = w - 2 * m - 4 * MM, h - 2 * m - head - 10 * MM
    page.rect(px, py, pw, ph, fill=WHITE, r=2 * MM)
    who = str(c.get("about") or "").strip()
    person = game.person(who)
    ty = py + 3 * MM
    if t["named"] and who:
        photo = person.get("_photo") if person else None
        if photo:
            page.circle(px + pw / 2, ty + 9 * MM, 9.4 * MM, fill=col)
            page.image(photo, px + pw / 2 - 8.6 * MM, ty + 0.4 * MM, 17.2 * MM, 17.2 * MM, circle=True)
            ty += 19.5 * MM
        page.box_text(who.upper(), px + 2 * MM, ty, pw - 4 * MM, 9 * MM, disp, 22, 9, accent_on_white(col),
                      most_lines=1, what=f'The name "{who}" doesn\'t fit on a card: use a shorter name or nickname.')
        ty += 10 * MM
    answer_h = 9 * MM if not t["named"] else 0
    text = str(c.get("text") or "").strip()
    rsize, _l, rok = page.box_text(text, px + 3 * MM, ty, pw - 6 * MM, py + ph - ty - answer_h - 2 * MM, bold, 13,
                                   6.8, PAPER_INK, leading=1.17,
                                   what=f'The {t["head"].lower()} card "{short(text, 44)}": the words don\'t fit, even '
                                        "small. Cut them down (about 35 words).")
    if rok and rsize < 8.5:
        page.pdf.note(f'The {t["head"].lower()} card "{short(text, 34)}": the words only fit small. Shorter reads '
                      "better out loud.")
    if answer_h:
        ay = py + ph - answer_h
        page.line(px + 4 * MM, ay, px + pw - 4 * MM, ay, mix(col, WHITE, 0.5), 0.6, dash=[2, 2])
        page.save()
        page.rotate(180, px + pw / 2, ay + answer_h / 2)
        label = f"{t['answer']}: {who or '?'}"
        page.box_text(label, px + 3 * MM, ay + 1 * MM, pw - 6 * MM, answer_h - 2 * MM, font_for("heavy"), 9.5, 5.5,
                      accent_on_white(col), most_lines=2, leading=1.0)
        page.restore()
    page.box_text(t["foot"], x + m + 3 * MM, y + h - m - 9.6 * MM, w - 2 * m - 6 * MM, 9 * MM, bold, 7.4, 5, on,
                  leading=1.1, most_lines=3)


def roast_special(page, x, y, game, kind, w=CARD_W, h=CARD_H, who=None):
    """The cards every roast deck gets: how to play, the card types, Not Tonight and Best Sport."""
    ink = game.look["ink"] if lum(game.look["bg"]) < 0.5 else PAPER_INK
    col = {"rules": game.look["bg"], "types": game.look["bg"], "veto": game.col(5), "crown": game.col(3)}[kind]
    m = card_frame(page, x, y, w, h, col)
    on = ink_on(col)
    disp, body, bold = game.look["display_font"], font_for("body"), font_for("bold")
    title = {"rules": "HOW TO PLAY", "types": "THE CARDS", "veto": "NOT TONIGHT", "crown": "BEST SPORT"}[kind]
    page.box_text(title, x + m + 3 * MM, y + m + 1.5 * MM, w - 2 * m - 6 * MM, 10 * MM, disp, 18, 8, on,
                  most_lines=1)
    px, py = x + m + 2 * MM, y + m + 12.5 * MM
    pw, ph = w - 2 * m - 4 * MM, h - 2 * m - 15 * MM
    if kind in ("rules", "types"):
        page.rect(px, py, pw, ph, fill=WHITE, r=2 * MM)
        if kind == "rules":
            items = [(None, f"{i}. {t}") for i, t in enumerate(roast_rules(game), 1)]
        else:
            used = [k for k in ROAST_TYPES if any(c["type"] == k for c in game.rcards)]
            items = [(ROAST_TYPES[k]["head"], ROAST_TYPES[k]["about"]) for k in used]
        for size in [s / 4 for s in range(36, 19, -1)]:
            lines_all = [([head] if head else []) + wrap_words(body, t, size, pw - 6 * MM) for head, t in items]
            hh = sum(len(ls) for ls in lines_all) * size * 1.14 + len(items) * size * 0.45
            if hh <= ph - 5 * MM:
                break
        else:
            page.pdf.problem("The roast deck's rule cards don't fit: use fewer card types.")
        yy = py + 2.5 * MM
        for (head, _t), ls in zip(items, lines_all):
            for j, ln in enumerate(ls):
                page.text(ln, px + 3 * MM, yy + size * 0.9, bold if head and j == 0 else body, size, PAPER_INK)
                yy += size * 1.14
            yy += size * 0.45
        return
    draw_icon(page, "stop" if kind == "veto" else "crown", x + w / 2, py + ph * 0.32, 26 * MM, on)
    if kind == "veto" and who:
        page.box_text(f"{who}'s", px + 3 * MM, py + ph * 0.06 - 2 * MM, pw - 6 * MM, 7 * MM, bold, 11, 6, on,
                      most_lines=1)
    text = ("Play this to skip one card about you. No questions asked." if kind == "veto"
            else "Whoever kept the most cards wins this. Bragging rights until the next game night.")
    page.box_text(text, px + 3 * MM, py + ph * 0.6, pw - 6 * MM, ph * 0.38, bold, 11.5, 7, on, leading=1.18)


def roast_back(page, x, y, game, w=CARD_W, h=CARD_H):
    bg = game.look["bg"]
    m = card_frame(page, x, y, w, h, bg)
    page.save()
    page.clip(rrect(x + m, y + m, w - 2 * m, h - 2 * m, 3 * MM))
    page.alpha(0.22)
    step = 10 * MM
    k = 0
    for r in range(int(h / step) + 2):
        for c in range(int(w / step) + 2):
            draw_icon(page, "flame", x + m + c * step + (step / 2 if r % 2 else 0), y + m + r * step, 5 * MM,
                      game.col(k % 6))
            k += 1
    page.restore()
    on = ink_on(bg)
    page.circle(x + w / 2, y + h * 0.36, 14 * MM, fill=game.col(0))
    draw_icon(page, "flame", x + w / 2, y + h * 0.355, 17 * MM, ink_on(game.col(0)))
    page.box_text(game.name.upper(), x + m + 4 * MM, y + h * 0.55, w - 2 * m - 8 * MM, 18 * MM,
                  game.look["display_font"], 24, 9, on, most_lines=2, leading=1.0)
    page.box_text("Draw one. Read it out loud.", x + m + 4 * MM, y + h - m - 11 * MM, w - 2 * m - 8 * MM, 6 * MM,
                  font_for("bold"), 8.5, 5, mix(on, bg, 0.2), most_lines=1)


def roast_cover(pg, game, plan_lines):
    pw, ph = pg.w, pg.h
    lk = game.look
    pg.rect(0, 0, pw, ph * 0.42, fill=lk["bg"])
    pg.save()
    pg.clip(rrect(0, 0, pw, ph * 0.42))
    pg.alpha(0.16)
    for r in range(7):
        for c in range(12):
            draw_icon(pg, ["flame", "laugh", "mic", "eye"][(r + c) % 4], c * 54 + (27 if r % 2 else 0), r * 54 + 18,
                      22, game.col((r + c) % 6))
    pg.restore()
    m = 44
    pg.box_text(game.name.upper(), m, 44, pw - 2 * m, 150, lk["display_font"], 80, 20, ink_on(lk["bg"]),
                most_lines=2, leading=1.0)
    if game.tagline:
        pg.box_text(game.tagline, m, 196, pw - 2 * m, 36, font_for("bold"), 20, 9, game.col(0), most_lines=1)
    ages = str(game.raw.get("ages") or "18+").replace("Ages", "").strip()
    bits = [f"{game.roast_total()} cards", f"{len(game.people)} people", f"Ages {ages}"]
    widths = [measure(font_for("heavy"), b, 12) + 12 * 1.6 for b in bits]
    x = (pw - sum(widths) - 10 * (len(bits) - 1)) / 2
    for i, b in enumerate(bits):
        x += badge(pg, x, ph * 0.42 - 50, b, game.col(i), 12) + 10
    y = ph * 0.42 + 40
    body, bold = font_for("body"), font_for("bold")
    pg.text("How to play", m, y, lk["display_font"], 24, accent_on_white(game.col(0)))
    y += 14
    for i, t in enumerate(roast_rules(game), 1):
        pg.circle(m + 9, y + 12, 9, fill=game.col(0))
        pg.text(str(i), m + 9, y + 16, font_for("heavy"), 10, ink_on(game.col(0)), "center")
        size, lines, _ok = fit_lines(body, t, pw - 2 * m - 26, 30, 11, 8)
        pg.lines(lines, m + 26, y + 5, body, size, PAPER_INK, "left", 1.2)
        y += max(24, len(lines) * size * 1.2 + 8)
    y += 30
    pg.text("Print it", m, y, lk["display_font"], 20, accent_on_white(game.col(0)))
    y += 10
    for t in plan_lines:
        size, lines, _ok = fit_lines(body, t, pw - 2 * m - 14, 40, 10, 7.5)
        pg.text("•", m, y + 4 + size, bold, size, PAPER_INK)
        pg.lines(lines, m + 14, y + 4, body, size, PAPER_INK, "left", 1.2)
        y += len(lines) * size * 1.2 + 6
    pg.text("Every story in this deck stays on your computer. Play nice: anyone can skip a card with Not Tonight.",
            pw / 2, ph - 30, bold, 8, (0.4, 0.4, 0.42), "center")
    return pg



# ---------------------------------------------------------------- making the PDF

PARTS = ["cover", "howto", "rules", "board", "cards", "pieces"]


def card_pages(pdf, game, backs=True):
    """The cards, 9 to a page. With backs, each page of fronts is followed by its backs, mirrored, so a
    two-sided print puts every back behind its card."""
    slots, (gx, gy, cols, rows) = card_sheet_slots(game.paper)
    pw, ph = PAPER[game.paper]
    fronts, backs_out = [], []
    if game.kind == "board":
        items = game.all_cards()
    else:
        items = [("roast", c) for c in game.rcards] + [("special", "rules"), ("special", "types")] + \
                [("veto", p["name"]) for p in game.people for _ in range(p["_vetoes"])] + \
                ([("special", "crown")] if game.crown else [])
    for k in range(0, len(items), 9):
        chunk = items[k:k + 9]
        pg = pdf.page(pw, ph, "cards")
        fronts.append(pg)
        for (x, y), it in zip(slots, chunk):
            if game.kind == "board":
                card, deck = it
                art = game.art(f"card-{slugify(deck['name'])}-{slugify(card.get('title'))}",
                               f"card-{slugify(deck['name'])}")
                draw_card(pg, x, y, card, deck, game.look, art)
            elif it[0] == "roast":
                roast_card(pg, x, y, game, it[1])
            elif it[0] == "veto":
                roast_special(pg, x, y, game, "veto", who=it[1])
            else:
                roast_special(pg, x, y, game, it[1])
        cut_marks(pg, gx, gy, cols, rows, CARD_W, CARD_H)
        if backs:
            bp = pdf.page(pw, ph, "card backs")
            backs_out.append(bp)
            for i, it in enumerate(chunk):
                r, c = divmod(i, cols)
                x, y = gx + (cols - 1 - c) * CARD_W, gy + r * CARD_H
                if game.kind == "board":
                    draw_back(bp, x, y, it[1], game.look, game.name)
                else:
                    roast_back(bp, x, y, game)
    return fronts, backs_out


def piece_pages(pdf, game):
    """Pawns to fold, tokens to cut out and a die to fold, packed onto as few pages as they fit."""
    pw, ph = PAPER[game.paper]
    m = 36
    groups = []
    if game.pawns:
        tot = 2 * PAWN_FACE + 2 * PAWN_FOOT
        groups.append(("Pawns: cut out, fold in the middle (pictures outside) and glue the halves together. Fold "
                       "the pale ends out opposite ways so it stands.",
                       [(PAWN_W, tot, (lambda p: lambda pg, x, y: draw_pawn(pg, x, y, p, game.look))(p))
                        for p in game.pawns], 5 * MM))
    for t in game.tokens:
        if t["count"]:
            groups.append((f"{t.get('name') or 'Tokens'}: cut out {t['count']}.",
                           [(TOKEN_D, TOKEN_D, (lambda t: lambda pg, x, y: draw_token(pg, x + TOKEN_D / 2,
                                                                                     y + TOKEN_D / 2, t, game.look))(t))
                            for _ in range(t["count"])], 3 * MM))
    if game.print_die:
        faces = game.die_faces or ["1", "2", "3", "4", "5", "6"]
        n = max(1, min(2, game.dice))
        groups.append(("The die: cut round the outside, fold every line, and glue the grey tabs inside." +
                       (" Make two." if game.dice > 1 else ""),
                       [(4 * DIE + DIE * 0.28, 3 * DIE,
                         lambda pg, x, y, i=i: draw_die(pg, x, y, faces, game.col(i), game.look)) for i in range(n)],
                       8 * MM))
    pages = []
    if not groups:
        return pages
    pg = None
    y = 0
    body = font_for("bold")
    for head, items, gap in groups:
        lines = wrap_words(body, head, 10, pw - 2 * m)
        need_h = len(lines) * 13 + 8 + items[0][1]
        if pg is None or y + need_h > ph - m:
            pg = pdf.page(pw, ph, "pieces")
            pages.append(pg)
            y = m
        for ln in lines:
            pg.text(ln, m, y + 10, body, 10, PAPER_INK)
            y += 13
        y += 8
        x = m
        row_h = 0
        for w, h, draw in items:
            if x + w > pw - m + 0.1:
                x = m
                y += row_h + gap
                row_h = 0
            if y + h > ph - m:
                pg = pdf.page(pw, ph, "pieces")
                pages.append(pg)
                y = m
                x = m
                row_h = 0
            draw(pg, x, y)
            x += w + gap
            row_h = max(row_h, h)
        y += row_h + 12 * MM
    return pages


def footers(pdf, game):
    n = len(pdf.pages)
    grey = (0.45, 0.45, 0.48)
    for i, pg in enumerate(pdf.pages, 1):
        if pg.label == "cover":
            continue
        pg.text(f"{game.name}  ·  page {i} of {n}", pg.w / 2, pg.h - 7, font_for("body"), 6.5, grey, "center")


def build(game, out=None, only=None, backs=True, dry=False):
    """The whole game as one PDF (or only some parts of it). Returns the PDF and its page plan."""
    pdf = PDF(dry)
    parts = only or PARTS
    plan = []
    labels = []

    def mark(name, pages, advice):
        if pages:
            a, b = pdf.pages.index(pages[0]) + 1, pdf.pages.index(pages[-1]) + 1
            plan.append((name, a, b, advice))

    fronts, backs_pages = [], []
    if game.kind == "board":
        if "cover" in parts:
            mark("The cover", [cover_page(pdf, game)], "Optional. It's the front of the box.")
        howto = howto_page(pdf, game) if "howto" in parts else None
        if "rules" in parts:
            mark("The rules", rules_pages(pdf, game), "Plain paper.")
        if "board" in parts and game.layout != "none":
            mark("The board", board_pages(pdf, game, None), "Plain paper (thicker is better). One-sided.")
        if "cards" in parts and game.decks:
            fronts, backs_pages = card_pages(pdf, game, backs)
        if "pieces" in parts:
            mark("The pieces", piece_pages(pdf, game), "Card stock if you have it. One-sided.")
    else:
        pw, ph = PAPER[game.paper]
        cover = pdf.page(pw, ph, "cover") if "cover" in parts else None
        if "cards" in parts:
            fronts, backs_pages = card_pages(pdf, game, backs)
        if cover is not None:
            # drawn last, because its printing notes need the card pages' numbers
            roast_cover(cover, game, roast_plan(pdf, fronts, backs_pages))
            plan.append(("How to play and print", 1, 1, "Start here."))
    if fronts:
        nums_f = [pdf.pages.index(p) + 1 for p in fronts]
        if backs_pages:
            nums_b = [pdf.pages.index(p) + 1 for p in backs_pages]
            plan.append(("The cards", nums_f[0], nums_b[-1],
                         f"Fronts on pages {page_list(nums_f)}. Two-sided printer: print pages {nums_f[0]}-"
                         f"{nums_b[-1]} two-sided (flip on long edge), and each card gets its back. One-sided: "
                         f"print just {page_list(nums_f)}."))
        else:
            plan.append(("The cards", nums_f[0], nums_f[-1], "Card stock if you have it."))
    if game.kind == "board" and "howto" in parts and howto is not None:
        fill_howto(howto, game, sorted(plan, key=lambda p: p[1]), bool(backs_pages))
        plan.insert(0, ("How to print", pdf.pages.index(howto) + 1, pdf.pages.index(howto) + 1, "Start here."))
    footers(pdf, game)
    size = 0
    if not dry and out:
        size = pdf.save(out)
    for i, pg in enumerate(pdf.pages, 1):
        labels.append({"page": i, "part": pg.label})
    return pdf, sorted(plan, key=lambda p: p[1]), labels, size


def roast_plan(pdf, fronts, backs_pages):
    if not fronts:
        return ["Print the card pages on card stock if you have it."]
    nf = [pdf.pages.index(p) + 1 for p in fronts]
    out = [f"The cards are on pages {page_list(nf)}. Thick paper or card stock makes them feel real."]
    if backs_pages:
        nb = [pdf.pages.index(p) + 1 for p in backs_pages]
        out.append(f"Two-sided printer: print pages {nf[0]}-{nb[-1]} two-sided (\"flip on long edge\") and every "
                   f"card gets its back. One-sided: print just pages {page_list(nf)}.")
    out.append("Print at 100% (\"Actual size\"), then cut along the light lines. A paper trimmer does a whole row "
               "at once. Card sleeves with an old playing card behind each one feel like the real thing.")
    return out


def page_list(nums):
    if not nums:
        return ""
    if len(nums) > 2 and nums == list(range(nums[0], nums[0] + 2 * len(nums), 2)):
        return listing([str(n) for n in nums])
    return listing([str(n) for n in nums])


# ---------------------------------------------------------------- checking it

SENSITIVE = [
    ("health", r"rehab|addict|overdose|relaps|\bsober|cancer|chemo|tumou?r|diagnos|disorder|disease|illness|"
               r"hospital|surgery|depress|anxiety|panic attack|(?<!retail )therap|suicid|self[- ]harm|anorex|"
               r"bulimi|\badhd\b|autis|disabilit|wheelchair|infertil|\bivf\b|pregnan|miscarr|abortion"),
    ("bodies", r"\bweight\b|\bfat\b|fatty|obes|skinny|\bacne\b|\bbald|\bugly\b|\bbody\b|\bboobs?\b|\bteeth\b"),
    ("money and work", r"laid off|\bfired\b|out of work|unemploy|jobless|between jobs|lost (?:his|her|their|my|your|"
                       r"a|the) job|redundan|bankrupt|\bdebts?\b|\bevict|homeless|can'?t afford|food stamps|"
                       r"welfare|\bbroke\b|gambl|\bowe[sd]?\b[^.!?]{0,40}?(?:money|cash|rent|bucks|grand|\$|\d)|\bloans?\b|"
                       r"overdra|can'?t pay|borrowed money|repossess|payday|maxed out"),
    ("loss", r"funeral|\bdied\b|\bdying\b|\bdeath\b|passed away|\bgrie(?:f|ving)|widow"),
    ("the law", r"arrest|\bjail\b|prison|\bdui\b|\bdwi\b|\b(?:in|to) court\b|\bcourt (?:case|date)|lawsuit|"
                r"\bsued\b|criminal|police"),
    ("who someone loves", r"cheated|affair|came out|coming out|sexuality|\bgay\b|lesbian|bisexual|\btrans\b|"
                          r"divorce|\bdumped\b"),
    ("faith and background", r"religio|immigra|deport|racis|\baccent\b|ethnic"),
]


def stings(text):
    """The touchy topic a piece of text is about, and the word that gave it away, or None."""
    low = " " + str(text or "").lower() + " "
    for topic, pat in SENSITIVE:
        m = re.search(pat, low)
        if m:
            return topic, m.group(0).strip()
    return None


def fits_and_problems(game):
    pdf, _plan, _labels, _size = build(game, dry=True)
    return pdf


def placeholders(obj, path=""):
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            out += placeholders(v, f"{path}.{k}" if path else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out += placeholders(v, f"{path}[{i}]")
    elif isinstance(obj, str) and ("(example)" in obj or "TODO" in obj):
        out.append(path)
    return out


def check_board(game, fixes, checks, oks):
    g = game.raw
    if not game.goal:
        checks.append('There\'s no "goal": one line on how to win, for the top of the rules.')
    r = game.rules
    if not str(r.get("end") or "").strip():
        fixes.append('rules.end is empty: say exactly how the game ends and who wins (and what happens on a tie).')
    if not r.get("setup"):
        fixes.append("rules.setup is empty: list the steps to set up, in order.")
    if not r.get("turn"):
        fixes.append("rules.turn is empty: list what a player does on their turn, in order.")
    if len(r.get("setup") or []) > 7:
        checks.append(f"Setup has {len(r['setup'])} steps. Seven or fewer is easier to follow.")
    if len(r.get("turn") or []) > 5:
        checks.append(f"A turn has {len(r['turn'])} steps. Five or fewer keeps it learnable in five minutes.")
    n = rules_words(game)
    mins = reading_minutes(n)
    if n > 800:
        checks.append(f"The rules are {n} words, about {mins} minutes to read. To learn it in five minutes, "
                      "keep them under 600: cut \"more\", shorten the example, and let the cards explain themselves.")
    else:
        oks.append(f"The rules are {n} words: about {plural(mins, 'minute')} to read, so the rules page says "
                   f"\"Learn it in {learn_minutes(n)} minutes\".")
    long_ones = []
    for kind, c in rules_blocks(game):
        texts = [t for t, _r in c] if kind == "para" else c if kind in ("numbered", "bullets") else \
            [d for _c, _i, _n, d in c] if kind == "chips" else []
        for t in texts:
            for sent in re.split(r"(?<=[.!?])\s+", str(t)):
                if words(sent) > 28:
                    long_ones.append(sent[:60] + "...")
    if long_ones:
        checks.append(f"{plural(len(long_ones), 'sentence')} in the rules {'is' if len(long_ones) == 1 else 'are'} "
                      f"over 28 words: \"{long_ones[0]}\". Split {'it' if len(long_ones) == 1 else 'them'}.")
    text_all = " ".join(str(x) for x in [r.get("intro"), r.get("setup"), r.get("turn"), r.get("end"),
                                          r.get("more"), game.goal]).lower()
    for d in game.decks:
        if not d["cards"]:
            fixes.append(f'The deck "{d["name"]}" has no cards.')
        if not str(d.get("how") or "").strip() and d["name"].lower() not in text_all:
            checks.append(f'The rules never say when to draw a {d["name"]} card. Give the deck a "how" '
                          f'("Land on a ... space? Draw one and do what it says.").')
    said = " ".join(str(x) for x in [r.get("intro"), r.get("setup"), r.get("turn"), r.get("end"), r.get("more"),
                                      r.get("example"), r.get("quick"), r.get("teach"), game.goal]).lower()
    said = said.replace("\u2019", "'")
    raw_kinds = (g.get("board") or {}).get("kinds") or {}
    if game.layout in ("track", "loop"):
        home = "finish" if game.layout == "track" else "start"
        nm = str(game.kinds[home].get("name") or "")
        if isinstance(raw_kinds, dict) and home in raw_kinds and nm and nm.lower().replace("\u2019", "'") not in said:
            checks.append(f"The rules never name the {nm}, where you win. Say it in the goal or under Winning.")
    if game.layout == "loop":
        try:
            laps = int((g.get("board") or {}).get("laps") or 1)
        except (TypeError, ValueError):
            laps = 1
        nums = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
        if laps > 1 and not re.search(r"\b(?:%d|%s)\b" % (laps, nums.get(laps, "-")), said):
            checks.append(f"The board says {laps} laps, and the rules never say how many times round. Say it in the "
                          "goal and under Winning.")
    gone = [v.get("name") for k, v in game.kinds.items()
            if k not in game.used_kinds and k != "jump" and isinstance(raw_kinds, dict) and k in raw_kinds
            and len(str(v.get("name") or "")) > 3 and re.search(r"\b" + re.escape(str(v["name"]).lower()) + r"\b",
                                                               said)
            and not (k == "finish" and game.layout == "loop"
                     and str(v.get("name")).lower() == str(game.kinds["start"].get("name")).lower())]
    if gone and game.layout != "none":
        checks.append(f"The rules mention {listing([str(x) for x in gone])}, and "
                      f"{'it isn' if len(gone) == 1 else 'they aren'}'t on the board. Change the rules to match "
                      "the board.")
    names = {d["name"].lower() for d in game.decks}
    for k in game.used_kinds:
        v = game.kinds[k]
        if k not in ("start", "finish") and not str(v.get("does") or "").strip():
            checks.append(f'The "{v.get("name")}" space doesn\'t say what it does: give it a "does" line.')
        if v.get("draw") and str(v["draw"]).lower() not in names:
            fixes.append(f'The "{v.get("name")}" space draws from "{v["draw"]}", but there\'s no deck called that. '
                         f'The decks are: {listing([d["name"] for d in game.decks]) or "none yet"}.')
    unk = sorted({str(i) for i in [v.get("icon") for v in game.kinds.values()] +
                  [d.get("icon") for d in game.decks] + [c.get("icon") for d in game.decks for c in d["cards"]] +
                  [p.get("icon") for p in game.pawns] + [t.get("icon") for t in game.tokens]
                  if i and not known_icon(i)})
    if unk:
        checks.append(f"{listing(unk)} {'isn' if len(unk) == 1 else 'aren'}'t {'an icon' if len(unk) == 1 else 'icons'} "
                      "the tool draws, so a star is drawn instead. See them all: boardgame.py icons")
    if game.pawns_added:
        checks.append(f"pieces.pawns names {len(game.pawns) - game.pawns_added} of the {game.hi} pawns; the other "
                      f"{game.pawns_added} {'is' if game.pawns_added == 1 else 'are'} plain \"Player\" pawns. Give "
                      "every pawn a name and an icon that fit the theme.")
    if game.hi > 8:
        checks.append(f"{game.hi} players is a lot of pawns for one board: 8 at most works.")
    wordy = [str(c.get("title")) for d in game.decks for c in d["cards"] if words(str(c.get("text") or "")) > 30]
    if wordy:
        checks.append(f"{listing(wordy[:6])}{' ...' if len(wordy) > 6 else ''}: over 30 words on "
                      f"{'a card' if len(wordy) == 1 else 'the cards'}. About 25 is quick to read out loud.")
    total = len(game.all_cards())
    if game.decks:
        oks.append(f"{total} cards in {plural(len(game.decks), 'deck')}: {math.ceil(total / 9)} pages "
                   f"({math.ceil(total / 9) * 2} with their backs).")
    bd = g.get("board") if isinstance(g.get("board"), dict) else {}
    if game.layout in ("map", "grid", "none"):
        where = {"map": "places, not numbered spaces: use a place's name",
                 "grid": "squares, not numbered spaces: use a square, like E4",
                 "none": "no board"}[game.layout]
        for d in game.decks:
            for c in d["cards"]:
                to = c.get("to")
                if to is None:
                    continue
                if isinstance(to, (int, float)) or str(to).strip().isdigit():
                    checks.append(f'The card "{c.get("title")}" sends you to space {to}, but this board has {where}.')
                elif game.layout == "map" and str(to).strip().lower() not in {p["name"].lower() for p in game.places}:
                    checks.append(f'The card "{c.get("title")}" sends you to "{to}", and there\'s no place called that.')
        if isinstance(bd.get("kinds"), dict) and "jump" in bd["kinds"]:
            checks.append('The "jump" kind is only for tracks and loops (the arrows): this board has none, so it\'s '
                          "left out of the key. Take it out of board.kinds.")
        if bd.get("jumps"):
            checks.append("board.jumps (the arrows) are only for tracks and loops, so they're left out. "
                          + ("Use board.paths to join places." if game.layout == "map" else ""))
    if game.layout == "map":
        joined = {n for pth in game.paths for n in pth}
        alone = [p["name"] for p in game.places if p["name"] not in joined]
        if alone and game.paths:
            checks.append(f"{listing(alone)} {'isn' if len(alone) == 1 else 'aren'}'t joined to anywhere by a path, "
                          "so nobody can get there. Add a path in board.paths.")
        if len(game.places) < 3:
            fixes.append("A map needs at least 3 places in board.places.")
    if game.layout in ("track", "loop"):
        sp = sum(1 for s in game.spaces if s.get('kind') not in (None, 'start', 'finish'))
        oks.append(f"A {game.layout} of {len(game.spaces)} spaces, {sp} of them special, and "
                   f"{plural(len(game.jumps), 'arrow') if game.jumps else 'no arrows'}.")
        cyc = jump_cycle(game)
        if cyc:
            fixes.append(f"The arrows from spaces {listing([str(c + 1) for c in cyc])} send players round in a "
                         "circle forever. Move one.")


def jump_cycle(game):
    to = {a: z for a, z, _n in game.jumps}
    for a in to:
        seen, cur = [], a
        while cur in to:
            if cur in seen:
                return seen[seen.index(cur):]
            seen.append(cur)
            cur = to[cur]
    return None


def check_roast(game, fixes, checks, oks):
    if len(game.people) < 2:
        fixes.append("A roast deck needs at least two people in \"people\".")
    ids = {str(m["id"]): m for m in game.material if not m.get("skip")}
    held = [m for m in game.material if m.get("skip")]
    used = set()
    per = {p["name"]: 0 for p in game.people}
    for i, c in enumerate(game.rcards, 1):
        frm = c.get("from")
        frm = frm if isinstance(frm, list) else [frm] if frm is not None else []
        for f in frm:
            if str(f) in ids:
                used.add(str(f))
            elif any(str(m["id"]) == str(f) for m in held):
                checks.append(f'Card {i} comes from material {f}, which is marked "skip". Take the card out too, '
                              "or take the skip off.")
            else:
                checks.append(f'Card {i} says it\'s from material {f}, and there\'s no material {f}.')
        who = str(c.get("about") or "").strip()
        if not who:
            fixes.append(f'Card {i} ("{short(c.get("text"), 44)}") doesn\'t say who it\'s about.')
            continue
        person = game.person(who)
        if not person:
            fixes.append(f'Card {i} is about "{who}", who isn\'t in "people". Use the name exactly as it is there.')
            continue
        per[person["name"]] += 1
        t = ROAST_TYPES[c["type"]]
        if not t["named"]:
            first = person["name"].split()[0].lower()
            if re.search(r"\b" + re.escape(first) + r"\b", str(c.get("text") or "").lower()):
                checks.append(f'Card {i} is a {t["head"].lower()} card with {person["name"]}\'s name in it, which '
                              "gives away the answer.")
    missing = [m for k, m in ids.items() if k not in used]
    if missing:
        fixes.append(f"{plural(len(missing), 'thing')} you were given {'isn' if len(missing) == 1 else 'aren'}'t on a "
                     "card yet: " + "; ".join(f'{m["id"]}: "{str(m.get("text"))[:60]}"' for m in missing[:8]) +
                     (" ..." if len(missing) > 8 else "") + ". Every one goes on a card.")
    elif ids:
        oks.append(f"All {len(ids)} things you were given are on a card." if len(ids) > 1 else
                   "The one thing you were given is on a card.")
    if held:
        oks.append(f"Left out on purpose (\"skip\"): " + "; ".join(f'{m["id"]} ({m.get("about") or "?"})'
                                                                  for m in held[:8]) + ". Ask about "
                   f"{'it' if len(held) == 1 else 'them'} by name when you hand the deck over.")
    nobody = [n for n, k in per.items() if k == 0]
    if nobody:
        checks.append(f"{listing(nobody)} {'isn' if len(nobody) == 1 else 'aren'}'t on any card. Everyone at the "
                      "table should get exposed at least once.")
    some = {n: k for n, k in per.items() if k}
    if len(some) > 1 and len(game.rcards) >= 6:
        top, low = max(some, key=some.get), min(some, key=some.get)
        if some[top] >= 2 * some[low] and some[top] - some[low] >= 2:
            checks.append(f"{top} is on {some[top]} cards and {low} on {some[low]}. Spread it out: another card on "
                          f"{low} (one of their stories can go on a second card, as a vote or a story), or fewer "
                          f"on {top}.")
    if per:
        oks.append("Cards per person: " + ", ".join(f"{n} {k}" for n, k in per.items()) + ".")
    hits = []
    for i, c in enumerate(game.rcards, 1):
        frm = c.get("from")
        frm = frm if isinstance(frm, list) else [frm] if frm is not None else []
        texts = [c.get("text")] + [ids[str(f)].get("text") for f in frm if str(f) in ids]
        hit = next((h for h in map(stings, texts) if h), None)
        if hit:
            hits.append(f'card {i} ({hit[0]}: "{hit[1]}")')
    for k, m in ids.items():
        if k not in used and stings(m.get("text")):
            hit = stings(m.get("text"))
            hits.append(f'material {k} ({hit[0]}: "{hit[1]}")')
    if hits:
        checks.append("These touch things that can really sting: " + "; ".join(hits[:8]) +
                      (" ..." if len(hits) > 8 else "") + ". Ask about each one by name when you hand the deck over, "
                      "and keep it only if that person laughs about it too. Until they say yes, mark its material "
                      "\"skip\": true and leave its card out.")
    if len(game.rcards) < 12:
        checks.append(f"{len(game.rcards)} cards is a short game (about a minute a card). 20 or more makes a "
                      "proper night of it.")
    def as_int(v):
        try:
            return int(v)
        except (TypeError, ValueError):
            return None
    rv = as_int(game.raw.get("vetoes", 1))
    if rv is not None and not 0 <= rv <= 3:
        checks.append(f'"vetoes" is {rv}, and it goes from 0 to 3, so it counts as {max(0, min(3, rv))}.')
    for p in game.people:
        pv = as_int(p.get("vetoes")) if p.get("vetoes") is not None else None
        if pv is not None and not 0 <= pv <= 3:
            checks.append(f'{p["name"]}\'s "vetoes" is {pv}, and it goes from 0 to 3, so they get '
                          f'{max(0, min(3, pv))}.')
    none = [p["name"] for p in game.people if not p["_vetoes"]]
    if none:
        checks.append(f"{listing(none)} {'has' if len(none) == 1 else 'have'} no Not Tonight card, so "
                      f"{'they' if len(none) > 1 else 'they'} can't skip a card that hurts. One each is kinder.")
    oks.append(f"{plural(len(game.rcards), 'roast card')}, plus {game.roast_total() - len(game.rcards)} game cards "
               "(how to play, the card types, Not Tonight and Best Sport): "
               f"{game.roast_total()} in all.")


def quick_fixes(game):
    """The FIX lines that don't need the game drawn: for print, so it says what check would."""
    fixes = list(game.issues)
    ph = placeholders(game.raw)
    if ph:
        fixes.append(f"There's still example text in {listing(ph[:5])}{' ...' if len(ph) > 5 else ''}. Replace "
                     "everything marked (example) with the real game.")
    (check_board if game.kind == "board" else check_roast)(game, fixes, [], [])
    return fixes


def run_check(game):
    fixes, checks, oks = list(game.issues), [], []
    pdf = fits_and_problems(game)
    fixes += pdf.problems
    checks += pdf.notes
    if pdf.missing:
        ems = "".join(sorted(pdf.missing))[:20]
        checks.append(f"These can't be printed, so they're left out: {ems} (emoji mostly). Use words instead.")
    ph = placeholders(game.raw)
    if ph:
        fixes.append(f"There's still example text in {listing(ph[:5])}{' ...' if len(ph) > 5 else ''}. Replace "
                     "everything marked (example) with the real game.")
    if game.kind == "board":
        check_board(game, fixes, checks, oks)
        rp = sum(1 for p in pdf.pages if p.label == "rules")
        if rp > 1:
            checks.append(f"The rules take {rp} pages. One page is quicker to learn: shorten the example and "
                          "\"more\", and keep each space's \"does\" and each deck's \"how\" short.")
    else:
        check_roast(game, fixes, checks, oks)
    oks.append(f"{len(pdf.pages)} pages in all.")
    return fixes, checks, oks


# ---------------------------------------------------------------- the playtest

def playtest(game, players, games=2000, seed=7):
    """Plays the game thousands of times with dice, following every space and card that says how it moves
    you, to see how long it really takes."""
    import random
    rnd = random.Random(seed)
    n = len(game.spaces)
    loop = game.layout == "loop"
    laps = int((game.raw.get("board") or {}).get("laps") or 1)
    exact = bool((game.raw.get("board") or {}).get("exact"))
    faces = game.die_faces or ["1", "2", "3", "4", "5", "6"]
    vals = [int(f) if f.isdigit() else 0 for f in faces]
    dice = max(1, game.dice or 1)
    decks = {d["name"].lower(): [c for c in d["cards"] for _ in range(c["count"])] for d in game.decks}
    acts = 0
    follow = 0
    for d in decks.values():
        for c in d:
            acts += 1
            if any(k in c for k in ("move", "to", "skip", "again")):
                follow += 1
    goal = n * laps if loop else n - 1
    turns_list, stuck, lands = [], 0, {}
    for _g in range(games):
        pos = [0] * players
        skip = [0] * players
        rounds = 0
        done = False
        while not done and rounds < 400:
            rounds += 1
            for p in range(players):
                if skip[p]:
                    skip[p] -= 1
                    continue
                again = True
                rolls = 0
                while again and rolls < 3:
                    again = False
                    rolls += 1
                    roll = sum(rnd.choice(vals) for _ in range(dice))
                    newp = pos[p] + roll
                    if not loop and newp >= goal:
                        if exact and newp > goal:
                            newp = pos[p]
                        else:
                            done = True
                            break
                    pos[p] = newp
                    for _chain in range(12):
                        idx = pos[p] % n
                        s = game.spaces[idx]
                        kind = s.get("kind")
                        before = pos[p]
                        if kind and kind not in ("start", "finish"):
                            lands[kind] = lands.get(kind, 0) + 1
                        eff = dict(game.kinds.get(kind, {})) if kind else {}
                        if "to" in s:
                            pos[p] = s["to"] + (pos[p] // n) * n if loop else s["to"]
                        if eff.get("move"):
                            pos[p] = max(0, pos[p] + int(eff["move"]))
                        if eff.get("skip"):
                            skip[p] += int(eff["skip"])
                        if eff.get("again"):
                            again = True
                        if eff.get("draw") and decks.get(str(eff["draw"]).lower()):
                            c = rnd.choice(decks[str(eff["draw"]).lower()])
                            if c.get("move"):
                                pos[p] = max(0, pos[p] + int(c["move"]))
                            if c.get("to") is not None:
                                pos[p] = int(c["to"]) - 1
                            if c.get("skip"):
                                skip[p] += int(c["skip"])
                            if c.get("again"):
                                again = True
                        if pos[p] == before:
                            break
                        if not loop and pos[p] >= goal:
                            done = True
                            break
                    else:
                        stuck += 1
                    if loop and pos[p] >= goal:
                        done = True
                    if done:
                        break
                if done:
                    break
        turns_list.append(rounds)
    turns_list.sort()
    avg = sum(turns_list) / len(turns_list)
    p10, p90 = turns_list[len(turns_list) // 10], turns_list[len(turns_list) * 9 // 10]
    draw_kinds = [k for k, v in game.kinds.items() if v.get("draw")]
    draws_per_round = sum(lands.get(k, 0) for k in draw_kinds) / max(1, sum(turns_list))
    sec = 20 + 15 * draws_per_round / max(1, players)
    return {"avg": avg, "p10": p10, "p90": p90, "long": turns_list[-1], "stuck": stuck, "lands": lands,
            "minutes": avg * players * sec / 60, "sec": sec, "acts": acts, "follow": follow, "games": games,
            "capped": sum(1 for t in turns_list if t >= 400)}


# ---------------------------------------------------------------- pictures you add

STYLE_ART = {
    "playful": "cheerful cartoon illustration, thick clean outlines, bright flat colours",
    "classic": "vintage board game illustration, warm painted style, rich reds and golds",
    "spooky": "spooky storybook illustration, moonlit purples and pumpkin oranges",
    "retro": "1970s retro illustration, orange and teal, soft halftone texture",
    "sleek": "clean modern vector illustration, dark background, glowing neon accents",
    "nature": "soft watercolour illustration, greens and earth tones",
    "roast": "bold comic illustration, punchy colours, big expressions",
}


def art_slots(game):
    out = []
    idea = str(game.raw.get("idea") or game.tagline or game.name).strip().rstrip(".")
    idea = re.sub(r"^(make\s+(me\s+)?)?(a|an)\s+(board\s+|card\s+)?game\s+(about|where|with|for)\s+", "", idea,
                  flags=re.I)
    st = STYLE_ART.get(game.look["style"], STYLE_ART["playful"])
    if game.kind == "board":
        out.append(("cover", "the box cover, the middle of page 1", "4:3",
                    f"Board game box cover art for \"{game.name}\", a game about {idea}. {st}. One big clear scene "
                    "with the main character up front, room at the top, no text, no letters, no logos."))
        for d in game.decks:
            out.append((f"card-{slugify(d['name'])}", f"every {d['name']} card (unless a card has its own)", "16:9",
                        f"Wide illustration for the {d['name']} cards in a board game about {idea}. "
                        f"{st}. One simple subject in the middle on a plain light background, readable when small, "
                        "no text, no letters."))
            for c in d["cards"]:
                out.append((f"card-{slugify(d['name'])}-{slugify(c.get('title'))}", f"the \"{c.get('title')}\" card",
                            "16:9", f"Illustration for a board game card called \"{c.get('title')}\" ({c.get('text')}) "
                                   f"in a game about {idea}. {st}. One simple subject, plain light background, no "
                                   "text, no letters."))
        for p in game.pawns:
            out.append((f"pawn-{slugify(p.get('name'))}", f"the {p.get('name')} pawn", "1:1",
                        f"Character portrait of {p.get('name')} for a board game about {idea}. {st}. Head and "
                        "shoulders, centred, plain white background, no text."))
    return out


def convert_picture(src, dest_stem):
    """A picture copied in as a JPG or PNG the PDF can use. Other kinds (HEIC from an iPhone, WebP...)
    are turned into a JPG on a Mac."""
    src = Path(src).expanduser()
    if not src.is_file():
        die(f"There's no picture at {src}.")
    head = src.read_bytes()
    dest_stem.parent.mkdir(parents=True, exist_ok=True)
    for old in dest_stem.parent.glob(dest_stem.name + ".*"):
        old.unlink()
    is_jpg, is_png = head[:2] == b"\xff\xd8", head[:8] == b"\x89PNG\r\n\x1a\n"
    if (is_jpg or is_png) and cut_short(head):
        die(f"{src.name} stops part of the way through (a download that didn't finish?). Save it again.")
    info = jpeg_info(head) if is_jpg else None
    if is_png or (info and info[2] in (1, 3)):
        out = dest_stem.with_suffix(".jpg" if is_jpg else ".png")
        shutil.copyfile(src, out)
        return out
    if shutil.which("sips"):
        out = dest_stem.with_suffix(".jpg")
        r = subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "90", "-Z", "2400", str(src),
                            "--out", str(out)], capture_output=True, text=True)
        if r.returncode == 0 and out.is_file() and jpeg_info(out.read_bytes()):
            return out
    die(f"{src.name} isn't a JPG or a PNG, and this computer can't change it into one. Save it as a JPG "
        "(any photo app's Export does it) and add that.")


# ---------------------------------------------------------------- the commands

TEMPLATE_BOARD = {
    "kind": "board", "name": "", "idea": "", "tagline": "(example) One line that makes people want to play.",
    "players": "2-4", "minutes": 20, "ages": "8+", "style": "playful", "paper": "letter",
    "goal": "(example) Be the first to reach the finish.",
    "board": {
        "layout": "track", "size": "medium", "spaces": 36,
        "special": {"4": "bonus", "8": "draw", "13": "trap", "17": "draw", "21": "bonus", "26": "trap",
                    "30": "draw", "34": "trap"},
        "jumps": [{"from": 10, "to": 19}, {"from": 32, "to": 23}],
        "kinds": {
            "start": {"name": "Start"}, "finish": {"name": "Finish"},
            "jump": {"name": "Shortcut", "does": "Land where an arrow starts? Follow it, up or down."},
            "draw": {"name": "(example) Card", "does": "Draw a card.", "icon": "card", "draw": "Cards"},
            "bonus": {"name": "(example) Bonus", "does": "Move ahead 2.", "icon": "star", "move": 2},
            "trap": {"name": "(example) Trap", "does": "Go back 3.", "icon": "warning", "move": -3},
        },
    },
    "decks": [{"name": "Cards", "icon": "card", "how": "Land on a Card space? Draw one, do what it says, then "
                                                     "put it at the bottom.",
               "cards": [{"title": "(example) Lucky Break", "text": "Move ahead 3 spaces.", "icon": "star",
                          "count": 4, "move": 3},
                         {"title": "(example) Oops", "text": "Go back 2 spaces.", "icon": "warning", "count": 4,
                          "move": -2},
                         {"title": "(example) Nap Time", "text": "Miss your next turn.", "icon": "moon",
                          "count": 2, "skip": 1}]}],
    "pieces": {"pawns": [{"name": "(example) Red", "icon": "person"}], "tokens": [], "dice": 1},
    "rules": {
        "intro": "(example) Two sentences of story: who you are and what you're after.",
        "setup": ["(example) Put the board in the middle and everyone's pawn on Start.",
                  "Shuffle the cards and put them face down by the board.", "The youngest player goes first."],
        "turn": ["(example) Roll the die and move that many spaces.", "Do what the space says.",
                 "Then it's the next player's turn (to the left)."],
        "end": "(example) The first to reach the Finish wins. You don't need the exact number.",
        "more": ["(example) Two pawns can share a space."],
        "example": "(example) A turn, told as a tiny story with real numbers.",
        "teach": "(example) The whole game in about 60 words, to read out loud.",
    },
}

TEMPLATE_ROAST = {
    "kind": "roast", "name": "", "tagline": "(example) Every card exposes someone.", "style": "roast",
    "paper": "letter",
    "people": [{"name": "(example) Sam"}, {"name": "(example) Alex"}],
    "material": [{"id": 1, "about": "(example) Sam", "text": "(example) what they told you, as they said it"}],
    "cards": [{"type": "story", "about": "(example) Sam", "from": 1, "text": "(example) Tell us about..."}],
    "vetoes": 1,
}


def cmd_new(a):
    name = " ".join(a.name).strip()
    if not name:
        die('Give the game a name: boardgame.py new "Sock Bandit" --idea "a game about..."')
    if len(name) > 40:
        die(f"That name is {len(name)} letters long. Keep it to 40 (a longer line is a tagline).")
    folder = home() / slugify(name)
    if (folder / "game.json").exists():
        die(f'There\'s already a game called "{name}" in {folder}. Work on it with --game "{name}", or pick '
            "another name.")
    folder.mkdir(parents=True, exist_ok=True)
    t = json.loads(json.dumps(TEMPLATE_ROAST if a.roast else TEMPLATE_BOARD))
    t["name"] = name
    if a.idea and not a.roast:
        t["idea"] = a.idea
    if a.paper:
        t["paper"] = a.paper
    if a.style:
        t["style"] = a.style
    write_json(folder / "game.json", t)
    set_current(folder)
    out("NEW", f"{folder}")
    out("GAME", "game.json is a template, with (example) wherever your game goes.")
    if a.roast:
        out("NEXT", "Put every name, joke and story you were given into people and material (word for word), then "
                    "one card for each, and run: boardgame.py check")
    else:
        out("NEXT", "Write the whole game into game.json, then run: boardgame.py check")


def cmd_check(a):
    game = Game(resolve_game(a))
    fixes, checks, oks = run_check(game)
    for o in oks:
        out("OK", o)
    for c in checks:
        out("CHECK", c)
    for f in fixes:
        out("FIX", f)
    if fixes:
        out("NEXT", "Fix those in game.json, then run check again.")
        sys.exit(1)
    extra = " (and playtest, to time it)" if game.kind == "board" and game.layout in ("track", "loop") else ""
    out("READY", f"It all fits. Next: boardgame.py print{extra}")


def cmd_print(a):
    folder = resolve_game(a)
    game = Game(folder)
    saved = []
    if a.paper and a.paper != game.paper:
        game.paper = a.paper
        saved.append(("paper", a.paper))
    if a.size and game.kind == "board" and a.size != game.size:
        game.size = a.size
        saved.append(("size", a.size))
    if saved:
        raw = read_json(folder / "game.json")
        for k, v in saved:
            if k == "size":
                if not isinstance(raw.get("board"), dict):
                    raw["board"] = {}
                raw["board"]["size"] = v
            else:
                raw[k] = v
        write_json(folder / "game.json", raw)
        out("SAVED", f"{listing([f'{k} {v}' for k, v in saved])} in game.json, so check and look use "
                     f"{'it' if len(saved) == 1 else 'them'} too.")
    only = None
    if a.only:
        only = [p.strip().lower() for p in a.only.split(",") if p.strip()]
        bad = [p for p in only if p not in PARTS]
        if bad:
            die(f'{listing(bad)} {"isn" if len(bad) == 1 else "aren"}\'t parts. The parts are: {", ".join(PARTS)}.')
    stem = slugify(game.name)
    outp = folder / (f"{stem}.pdf" if not only else f"{stem} ({', '.join(only)}).pdf")
    pdf, plan, labels, size = build(game, outp, only, backs=not a.no_backs)
    out("PDF", f"{outp}  ({len(pdf.pages)} pages, {size / 1048576:.1f} MB)")
    for name, f, l, advice in plan:
        out("PAGES", f"{name}: {'page ' + str(f) if f == l else f'pages {f}-{l}'}. {advice}")
    fixes = list(dict.fromkeys(quick_fixes(game) + pdf.problems))
    for f in fixes:
        out("FIX", f)
    for n in dict.fromkeys(pdf.notes):
        out("CHECK", n)
    if pdf.missing:
        out("CHECK", f"Left out (no font has them): {''.join(sorted(pdf.missing))[:20]}")
    look = folder / "look"
    stale = list(look.glob("*.png"))
    for old in stale:
        old.unlink()
    try:
        look.rmdir()
    except OSError:
        pass
    if stale:
        out("LOOK", "Cleared the old pictures in look/: they showed the game before this print. Run look again for "
                    "new ones.")
    sheet = folder / "preview.png"
    if contact_sheet(outp, sheet, width=230, cols=6):
        hint = ("look cards, or look card 3 (a card's number)" if game.kind == "roast" else
                "look board (or cover, rules, cards, pieces, or card \"Its Title\")")
        out("PREVIEW", f"{sheet} (every page, small). Look closer: boardgame.py {hint}")
    else:
        sheet.unlink(missing_ok=True)
        out("PREVIEW", "This computer can't draw pictures of the pages (that needs a Mac, or pdftoppm). Open the "
                       "PDF to check it.")
    if fixes:
        out("NEXT", "The PDF is made, but fix those first: change game.json, run check, then print again.")
    else:
        out("NEXT", "Look at the preview, then open the PDF and print it at 100% (Actual size).")


def mini_pdf(game, what, name=None):
    """One thing on a page of its own, big, to look at closely."""
    pdf = PDF()
    if what == "board":
        f, W, H, _t = board_form(pdf, game)
        pg = pdf.page(W, H, "board")
        pg.use_form(f)
        return pdf, 1800
    if what == "card":
        want = slugify(name) if name else ""
        if game.kind == "board":
            for d in game.decks:
                for c in d["cards"]:
                    if slugify(c.get("title")) == want or not want:
                        pg = pdf.page(CARD_W, CARD_H, "card")
                        art = game.art(f"card-{slugify(d['name'])}-{slugify(c.get('title'))}",
                                       f"card-{slugify(d['name'])}")
                        draw_card(pg, 0, 0, c, d, game.look, art)
                        pg2 = pdf.page(CARD_W, CARD_H, "back")
                        draw_back(pg2, 0, 0, d, game.look, game.name)
                        return pdf, 700
            titles = [str(c.get("title")) for d in game.decks for c in d["cards"]]
            if not titles:
                die("This game has no cards yet.")
            shown = titles if len(titles) <= 40 else titles[:40] + [f"{len(titles) - 40} more"]
            die(f'There\'s no card called "{name}". The cards are: {listing(shown)}.')
        for kind in ("rules", "types", "veto", "crown"):
            if want == kind:
                pg = pdf.page(CARD_W, CARD_H, "card")
                roast_special(pg, 0, 0, game, kind, who=game.people[0]["name"] if game.people else None)
                return pdf, 700
        name = str(name or "").strip()
        for i, c in enumerate(game.rcards, 1):
            if (name.isdigit() and int(name) == i) or (not name.isdigit() and want and
                                                         want in slugify(c.get("text"))) or not want:
                pg = pdf.page(CARD_W, CARD_H, "card")
                roast_card(pg, 0, 0, game, c)
                pg2 = pdf.page(CARD_W, CARD_H, "back")
                roast_back(pg2, 0, 0, game)
                return pdf, 700
        die(f'There\'s no card "{name}": use its number (1 to {len(game.rcards)}), a word from it, or rules, '
            "types, veto or crown.")
    return None, 0


def cmd_look(a):
    folder = resolve_game(a)
    game = Game(folder)
    what = {"print": "howto", "back": "backs", "piece": "pieces"}.get(a.what.lower(), a.what.lower())
    look = folder / "look"
    if what in ("board", "card"):
        if what == "board" and (game.kind != "board" or game.layout == "none"):
            die("This game has no board.")
        pdf, width = mini_pdf(game, what, " ".join(a.name) if a.name else None)
        look.mkdir(exist_ok=True)
        tmp = look / ".look.pdf"
        pdf.save(tmp)
        files = render_pages(tmp, look, width=width)
        tmp.unlink(missing_ok=True)
        names = ["board.png"] if what == "board" else ["card-front.png", "card-back.png"]
    else:
        part = {"cover": ["cover"], "rules": ["rules"], "cards": ["cards"], "backs": ["card backs"],
                "pieces": ["pieces"], "howto": ["how to print"], "print": ["how to print"]}.get(what)
        if not part:
            die(f'"{a.what}" isn\'t something to look at: use cover, howto, rules, board, cards, backs, pieces, or '
                'card "Its Title".')
        look.mkdir(exist_ok=True)
        tmp = look / ".look.pdf"
        pdf, _plan, _labels, _size = build(game, tmp)
        pages = [i for i, pg in enumerate(pdf.pages, 1) if pg.label in part]
        if not pages:
            tmp.unlink(missing_ok=True)
            die(f"This game has no {what} pages.")
        files = render_pages(tmp, look, width=1300, pages=pages[:6])
        tmp.unlink(missing_ok=True)
        names = []
        for f in files:
            m = re.search(r"page-0*(\d+)\.png$", f.name)
            names.append(f"{what}-page-{m.group(1) if m else len(names) + 1}.png")
        if len(pages) > 6:
            out("MORE", f"{len(pages)} {what} pages: these are the first 6.")
    if not files:
        die("This computer can't draw pictures of PDF pages (that needs a Mac, or pdftoppm on Linux). Open the "
            "PDF instead.")
    # each look replaces the last pictures of the same thing, and keeps the others
    stem = {"board": "board.png", "card": "card-*.png"}.get(what, f"{what}-page-*.png")
    for old in look.glob(stem):
        old.unlink()
    for f, nm in zip(files, names):
        f.rename(look / nm)
        out("LOOK", str(look / nm))
    for p in dict.fromkeys(pdf.problems):
        out("FIX", p)
    for n in dict.fromkeys(pdf.notes):
        out("CHECK", n)


def cmd_playtest(a):
    game = Game(resolve_game(a))
    if game.kind != "board" or game.layout not in ("track", "loop"):
        die("The playtest plays race games (a track, or a loop). For other games, play three turns in your head "
            "with the rules, and fix anything that isn't clear.")
    players = a.players or game.hi
    if jump_cycle(game):
        die("Two arrows send players round in a circle forever: run check, and fix that first.")
    r = playtest(game, players, a.games)
    out("PLAYED", f"{r['games']} games with {players} players and {plural(max(1, game.dice), 'die', 'dice')}.")
    out("LENGTH", f"A game takes {r['avg']:.0f} rounds on average (each player once a round): {r['p10']} in a "
                  f"quick one, {r['p90']} in a long one, {r['long']} at the very most.")
    mins = r["minutes"]
    out("TIME", f"About {mins:.0f} minutes with {players} players (at about {r['sec']:.0f} seconds a turn).")
    want = game.raw.get("minutes")
    try:
        want = float(want) if want else None
    except (TypeError, ValueError):
        want = None
    if want:
        if mins > want * 1.35:
            out("CHECK", f"That's longer than the {want:.0f} minutes on the box. Make it shorter (fewer spaces or "
                         "laps, fewer go-back spaces, or two dice), or change the box to about "
                         f"{5 * round(mins / 5):.0f} minutes.")
        elif mins < want * 0.6:
            out("CHECK", f"That's shorter than the {want:.0f} minutes on the box. Add spaces or laps, or more "
                         f"go-back spaces and cards, or change the box to about {max(5, 5 * round(mins / 5)):.0f} "
                         "minutes.")
        else:
            out("OK", f"That's close to the {want:.0f} minutes on the box.")
    if r["lands"]:
        per = ", ".join(f"{game.kinds[k].get('name', k)} {v / r['games']:.1f}" for k, v in
                        sorted(r["lands"].items(), key=lambda kv: -kv[1]))
        out("LANDINGS", f"Times someone lands on each special space in a game: {per}.")
    if r["acts"]:
        out("CARDS", f"The playtest follows {r['follow']} of {r['acts']} cards (the ones with move, to, skip or "
                     "again). The rest count as doing nothing here.")
    if r["stuck"]:
        out("FIX", f"Players got bounced between spaces forever {r['stuck']} times: two spaces send them to each "
                   "other. Change one.")
    if r["capped"]:
        out("CHECK", f"{r['capped']} games never ended. Something sends players back more than they move.")


def cmd_art(a):
    folder = resolve_game(a)
    game = Game(folder)
    if a.slot:
        if not a.file:
            die("Give the picture too: boardgame.py art cover ~/Downloads/cover.png")
        slots = {s[0] for s in art_slots(game)}
        if a.slot not in slots and not a.slot.startswith(("card-", "pawn-", "token-")):
            die(f'"{a.slot}" isn\'t a picture slot. Run boardgame.py art to see them.')
        dest = convert_picture(a.file, folder / "art" / a.slot)
        out("ADDED", f"{dest}")
        out("NEXT", "boardgame.py print, then look at it.")
        return
    for slot, where, ratio, prompt in art_slots(game):
        have = game.art(slot)
        out("SLOT", f"{slot}{'  (added)' if have else ''}: {where}, shape {ratio}")
        out("PROMPT", prompt)
    out("NEXT", "Make any you want (they're optional: the game prints without them), then: boardgame.py art "
                "SLOT the-picture.png")


def cmd_photo(a):
    folder = resolve_game(a)
    game = Game(folder)
    if game.kind != "roast":
        die("Photos are for roast decks (a face on every card about that person).")
    who = str(a.name).strip()
    person = game.person(who)
    if not person:
        die(f'"{who}" isn\'t in people. They are: {listing([p["name"] for p in game.people])}.')
    dest = convert_picture(a.file, folder / "photos" / slugify(person["name"]))
    raw = read_json(folder / "game.json")
    for p in raw.get("people") or []:
        if isinstance(p, dict) and str(p.get("name", "")).strip().lower() == person["name"].lower():
            p["photo"] = str(dest.relative_to(folder))
    write_json(folder / "game.json", raw)
    out("ADDED", f"{dest}: on every card about {person['name']} (not the guessing ones, which would give it away).")


def cmd_status(a):
    folder = resolve_game(a)
    game = Game(folder)
    out("GAME", f"{game.name}  ({folder})")
    if game.kind == "board":
        out("KIND", f"board game, {game.layout}" + (f" of {len(game.spaces)} spaces" if game.spaces else "") +
            f", {game.size} board, style {game.look['style']}, {game.paper} paper")
        out("CARDS", f"{len(game.all_cards())} in {plural(len(game.decks), 'deck')}")
        out("PIECES", f"{len(game.pawns)} pawns, {sum(t['count'] for t in game.tokens)} tokens, "
                      f"{plural(game.dice, 'die', 'dice')}")
        out("RULES", f"{rules_words(game)} words")
    else:
        out("KIND", f"roast deck: {len(game.rcards)} cards about {len(game.people)} people, "
                    f"{len(game.material)} things you were given")
    pdfs = sorted(folder.glob("*.pdf"), key=lambda p: p.stat().st_mtime, reverse=True)
    if pdfs:
        out("PDF", f"{pdfs[0]}  (made {datetime.datetime.fromtimestamp(pdfs[0].stat().st_mtime):%b %d, %H:%M})")
        out("NEXT", "Changed something? boardgame.py check, then print again.")
    else:
        out("NEXT", "boardgame.py check, then boardgame.py print")


def cmd_list(a):
    games = all_games()
    if not games:
        out("GAMES", f"none yet in {home()}")
        return
    cur = (home() / ".current").read_text(encoding="utf-8").strip() if (home() / ".current").exists() else ""
    for g in games:
        try:
            raw = json.loads((g / "game.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = {}
        kind = "roast deck" if raw.get("kind") == "roast" else "board game"
        out("GAME" + (" *" if g.name == cur else ""), f"{raw.get('name') or g.name}  ({kind}, --game \"{g.name}\")")


def cmd_styles(a):
    for k, v in STYLES.items():
        f = display_font(k)
        out(k.upper(), f"{v['about']}  (letters: {f.name if f else 'none found'})")


def cmd_icons(a):
    names = icon_names()
    out("ICONS", ", ".join(names))
    out("ALSO", 'any single letter or number ("A", "7"), or letter:X')
    if a.sheet:
        pdf = PDF()
        cols = 10
        rows = math.ceil(len(names) / cols)
        pg = pdf.page(cols * 70 + 20, rows * 80 + 20, "icons")
        pg.rect(0, 0, pg.w, pg.h, fill=WHITE)
        for i, n in enumerate(names):
            r, c = divmod(i, cols)
            x, y = 10 + c * 70, 10 + r * 80
            pg.rect(x + 4, y + 4, 62, 72, fill=(0.95, 0.95, 0.97), r=8)
            draw_icon(pg, n, x + 35, y + 32, 40, (0.15, 0.2, 0.35))
            pg.text(n, x + 35, y + 70, font_for("body"), 9, (0.2, 0.2, 0.2), "center")
        h = home()
        h.mkdir(parents=True, exist_ok=True)
        tmp = h / ".icons.pdf"
        pdf.save(tmp)
        d = h / ".icons"
        files = render_pages(tmp, d, width=1000)
        tmp.unlink(missing_ok=True)
        if files:
            out("SHEET", str(files[0]))


def cmd_doctor(a):
    ok = True
    out("PYTHON", f"{sys.version.split()[0]}")
    if sys.version_info < (3, 9):
        out("STOP", "Python 3.9 or newer is needed.")
        ok = False
    for role in ["body", "bold", "heavy"] + [k for k in STYLES]:
        f = display_font(role) if role in STYLES else find_font(role)
        label = {"body": "the words", "bold": "bold words", "heavy": "headings"}.get(role, f"the {role} style")
        out("FONT", f"{label}: {f.name if f else 'missing (a plainer font is used)'}")
    if not font_for("body"):
        ok = False
    fb = fallbacks()
    out("LETTERS", f"accents and other alphabets from: {', '.join(f.name for f in fb) or 'the main fonts only'}")
    tool = preview_tool()
    out("PREVIEW", {"mac": "pictures of the pages: yes (the Mac's own PDF tools)",
                    "pdftoppm": "pictures of the pages: yes (pdftoppm)"}.get(
        tool, "pictures of the pages: no. The PDF is fine; Claude just can't look at it. On Linux: "
              "sudo apt install poppler-utils"))
    out("PHOTOS", "iPhone (HEIC) photos: yes" if shutil.which("sips") else "photos: JPG and PNG")
    h = home()
    try:
        h.mkdir(parents=True, exist_ok=True)
        t = h / ".write-test"
        t.write_text("ok")
        t.unlink()
        out("GAMES", f"{h}")
    except OSError:
        out("STOP", f"Can't write to {h}. Set BOARDGAME_HOME to a folder you can write to.")
        ok = False
    out("READY" if ok else "NOT READY", "Everything's here." if ok else "Fix what's above.")


class Parser(argparse.ArgumentParser):
    def error(self, message):
        m = re.search(r"invalid choice: '([^']*)'", message)
        if m and "command" in message:
            die(f'"{m.group(1)}" isn\'t a command. Try: new, check, print, look, playtest, art, photo, status, '
                "list, styles, icons, doctor.")
        m = re.search(r"argument --?([\w-]+).*invalid choice: '([^']*)' \(choose from (.*)\)", message)
        if m:
            die(f"--{m.group(1)} is one of {m.group(3).replace(chr(39), '')}, not \"{m.group(2)}\".")
        m = re.search(r"argument --?([\w-]+).*invalid int value: '([^']*)'", message)
        if m:
            die(f"--{m.group(1)} needs a whole number, like 4, not \"{m.group(2)}\".")
        m = re.search(r"unrecognized arguments: (.*)", message)
        if m:
            first = m.group(1).split()[0]
            if first in ("--paper", "--size"):
                die(f'{first} goes with print, which saves it in game.json (or set "{first[2:]}" in game.json '
                    "yourself). Then every command uses it.")
            if first.startswith("-"):
                die(f"{first} isn't an option of that command. See them: boardgame.py COMMAND --help")
            die(f'"{m.group(1)}" is extra. A name with spaces goes in quotes: --game "Sock Bandit".')
        die(message[0].upper() + message[1:] + ".")


def main(argv=None):
    p = Parser(prog="boardgame.py", description="A whole board game, or a roast deck, as one PDF to print.")
    p.add_argument("--version", action="version", version=VERSION)
    p.add_argument("--game", dest="game_first", help="work on another game (its name or folder)")
    sub = p.add_subparsers(dest="cmd", metavar="command", parser_class=Parser)

    def add(name, fn, help_):
        s = sub.add_parser(name, help=help_)
        s.add_argument("--game", help="work on another game (its name or folder)")
        s.set_defaults(fn=fn)
        return s
    s = add("new", cmd_new, "start a game")
    s.add_argument("name", nargs="*")
    s.add_argument("--idea", help="the one sentence it's about")
    s.add_argument("--roast", action="store_true", help="a roast deck instead of a board game")
    s.add_argument("--paper", choices=list(PAPER), type=str.lower)
    s.add_argument("--style", choices=list(STYLES), type=str.lower)
    add("check", cmd_check, "check game.json: what's missing, what won't fit")
    s = add("print", cmd_print, "the whole game as one PDF")
    s.add_argument("--only", help="just some parts: " + ",".join(PARTS))
    s.add_argument("--no-backs", action="store_true", help="leave out the backs of the cards")
    s.add_argument("--paper", choices=list(PAPER), type=str.lower)
    s.add_argument("--size", choices=["small", "medium", "big"], type=str.lower,
                   help="the board: 1, 2 or 4 pages (saved in game.json)")
    s = add("look", cmd_look, "a big picture of one part, to check it")
    s.add_argument("what")
    s.add_argument("name", nargs="*")
    s = add("playtest", cmd_playtest, "play it thousands of times, to time it")
    s.add_argument("--players", type=int)
    s.add_argument("--games", type=int, default=2000)
    s = add("art", cmd_art, "picture slots and prompts, or add a picture")
    s.add_argument("slot", nargs="?")
    s.add_argument("file", nargs="?")
    s = add("photo", cmd_photo, "a roast deck: a face for someone's cards")
    s.add_argument("name")
    s.add_argument("file")
    add("status", cmd_status, "the game you're on")
    add("list", cmd_list, "every game")
    add("styles", cmd_styles, "the looks a game can have")
    s = add("icons", cmd_icons, "the icons the tool draws")
    s.add_argument("--sheet", action="store_true")
    add("doctor", cmd_doctor, "what this computer has")
    a = p.parse_args(argv)
    if not getattr(a, "fn", None):
        p.print_help()
        return
    if getattr(a, "game_first", None) and not getattr(a, "game", None):
        a.game = a.game_first
    a.fn(a)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except BrokenPipeError:
        os._exit(0)
