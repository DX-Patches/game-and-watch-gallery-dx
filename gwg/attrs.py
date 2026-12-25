"""Background colors that change while a screen runs (the engine side is src/attrs.asm and
src/attrs_engine.asm).

Miss marks: the game draws the head of whoever fell into the HUD as a map piece (00:1AB4 with a
group and a piece number). The engine notes the piece, and once the frame's work is done writes
the attributes the build made for it, in HBlanks after the piece's rows have been drawn: the
game's VBlank queue then brings the tiles, so every frame shows each cell's old tile with its old
attribute or its new tile with its new one, and the queue stays the game's own.

    marks = attrs.Marks(screen, group=3, cells=(14, 1, 19, 2))
    marks.head("Yoshi", (0xF8, 0xF9, 0xFA, 0xFB), colors=[...], borrow="carriage", paint=[...])
    screen.compile = marks.compile(the design's own compile)

A head's palette is one of the screen's (palette="sky"), a slot another palette left free
(merge(), slot=), or a borrowed slot: one whose own cells all lie below the marks, which holds the
head's colors at the top of the screen and its own colors from a line below the marks (raster).
"""

import copy

import design, floats, pal, romdata
from rombuild import tile_bytes

STAT_SPLIT_END = (0x0069, bytes((0xF1, 0xD9)))  # pop af / reti, after the pause bar's split
IDLE = (0x023E, bytes((0xFA, 0xA6, 0xC0)))  # ld a,[wStateChange], in the loop that halts between frames
PAUSE_EXIT = (0x0A, 0x5FD7, bytes((0x3E, 0x01, 0xE0, 0xFF)))  # ld a,$01 / ldh [rIE],a
STUB_ROOM = (0x0A, 0x7FF2)  # free bytes at the end of bank $0A: PauseExitIE
PAUSE_LINES = 32  # the pause bar's split comes at most at this line; a raster must not end it early
LINES = 144
# a mark cell's tile: its attribute is written; it borrows a slot
MARK_WRITE, MARK_BORROWS = 1, 2
SHADOW = 0xD000  # attrs.inc wShadow: per map cell, in WRAM bank 3


def offset(bank, addr):
    return addr if addr < 0x4000 else bank * 0x4000 + addr - 0x4000


def check_hooks(rom):
    """the original's bytes where attrs.asm patches it"""
    for at, was in (STAT_SPLIT_END, IDLE):
        if rom.data[at : at + len(was)] != was:
            raise SystemExit("%04X is not what attrs.asm patches" % at)
    bank, addr, was = PAUSE_EXIT
    o = offset(bank, addr)
    if rom.data[o : o + len(was)] != was:
        raise SystemExit("the pause exit is not what attrs.asm patches")
    o = offset(*STUB_ROOM)
    if set(rom.data[o : offset(STUB_ROOM[0], 0x8000)]) != {0xFF}:
        raise SystemExit("%02X:%04X-7FFF is not free" % STUB_ROOM)


def patched_offsets():
    """file offsets attrs.asm may change in the original ROM"""
    out = {at + k for at, was in (STAT_SPLIT_END, IDLE) for k in range(len(was))}
    out |= {offset(PAUSE_EXIT[0], PAUSE_EXIT[1]) + k for k in range(len(PAUSE_EXIT[2]))}
    out |= set(range(offset(*STUB_ROOM), offset(STUB_ROOM[0], 0x8000)))
    return out


def pieces(rom, group):
    """-> {piece: (x, y, w, h, tiles)}: the group's map pieces (00:1AB4's table at 00:1AED)"""
    e = romdata.BLOCK_TABLES + 3 * group
    table, bank = rom.data[e] | rom.data[e + 1] << 8, rom.data[e + 2]
    out = {}
    for i in range(256):
        d = rom.u16(bank, table + 2 * i)
        if not 0x4000 <= d < 0x8000:
            break
        w, h, dst = rom.u8(bank, d), rom.u8(bank, d + 1), rom.u16(bank, d + 2)
        if not (0 < w <= 32 and 0 < h <= 32 and 0x9800 <= dst < 0x9C00):
            break
        o = offset(bank, d + 4)
        cell = dst - 0x9800
        out[i] = (cell % 32, cell // 32, w, h, rom.data[o : o + w * h])
    return out


class Head:
    def __init__(self, name, tiles, palette, colors, borrow, slot, paint, letters, over):
        self.name, self.tiles = name, tuple(tiles)
        self.palette, self.borrow, self.slot = palette, borrow, slot
        self.colors = [pal.rgb555(c) for c in colors] if colors else None
        self.paint = paint
        self.letters = {k: pal.rgb555(v) for k, v in (letters or {}).items()}
        self.over = over


class Marks:
    def __init__(self, screen, group, cells, misses=None):
        """cells: (x0, y0, x1, y1) inclusive, where the game draws the heads. misses: the game's byte that
        counts them (for heads with over= paint)"""
        self.misses = misses
        self.group = group
        x0, y0, x1, y1 = cells
        self.cells = {(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)}
        self.rows = (y0, y1)
        self.heads, self.merges = [], []
        screen.dx_marks = self

    def head(self, name, tiles, palette=None, colors=None, borrow=None, slot=None, paint=None,
             letters=None, over=None):
        """tiles: top left, top right, bottom left, bottom right. palette: one of the screen's, or colors (four, in
        index order) with borrow= a palette whose slot it shares above a line, or slot= a slot merge() left free.
        paint: 16 rows of 16 letters, letters: letter -> color; without paint the tiles keep the copies the design
        made. over: dict(palette=an OBJ palette, letters=, paint=16 rows, "." clear), sprites for colors the head's
        palette lacks"""
        self.heads.append(Head(name, tiles, palette, colors, borrow, slot, paint, letters, over))

    def merge(self, name, into):
        """palette `name` has `into`'s colors in the same order: its cells use `into`'s slot, and
        its own is free for a head"""
        self.merges.append((name, into))

    def tiles(self):
        return {t: h for h in self.heads for t in h.tiles}

    def strip(self, frames):
        """copies of the frames with every head replaced by the pristine screen's tiles"""
        heads, base = self.tiles(), frames[0].bgmap()
        out = []
        for f in frames:
            m = f.bgmap()
            cells = [(x, y) for x, y in self.cells if m[y][x] in heads]
            if not cells:
                out.append(f)
                continue
            g = copy.copy(f)
            g.__dict__.pop("cache", None)
            vram = bytearray(f.vram)
            at = 0x1C00 if f.io[0x40] & 8 else 0x1800
            for x, y in cells:
                vram[at + y * 32 + x] = base[y][x]
            g.vram = bytes(vram)
            out.append(g)

        return out

    def compile(self, inner):
        """-> a compile function: the design's own compile without the heads, then the heads"""

        def compiled(frames):
            s = inner(self.strip(frames))
            self.finish(s, frames)
            return s

        return compiled

    def finish(self, s, frames):
        def fail(msg):
            raise design.DesignError("%s: %s" % (s.name, msg))

        for a, b in self.merges:
            i, j = s.palette_index(a), s.palette_index(b)
            if s.bg_colors[i] != s.bg_colors[j]:
                fail("palette %s does not have %s's colors" % (a, b))
            for row in s.attr:
                for x, v in enumerate(row):
                    if v & 7 == i:
                        row[x] = v & ~7 | j

        rows = s.attr[:18]
        heads, base = self.tiles(), frames[0].bgmap()
        raster = getattr(s, "raster_slots", {})
        attr_of = {}
        for h in self.heads:
            if h.palette:
                slot = s.palette_index(h.palette)
                colors = s.bg_colors[slot]
            elif h.borrow:
                slot, colors = s.palette_index(h.borrow), h.colors
                if raster.get(slot, (colors,))[0] != colors:
                    fail("slot %d is borrowed with two sets of colors" % slot)
                raster[slot] = (colors, self.rows, self.cells)
            else:
                slot, colors = h.slot, h.colors
                if any(v & 7 == slot for row in rows for v in row[:20]):
                    fail("slot %d for %s is not free" % (slot, h.name))
                s.bg_colors[slot] = list(colors)

            if h.paint:
                if len(h.paint) != 16 or any(len(r) != 16 for r in h.paint):
                    fail("%s: paint needs 16 rows of 16 letters" % h.name)
                for k, t in enumerate(h.tiles):
                    px = []
                    for r in range(8):
                        line = []
                        for c in range(8):
                            v = h.letters[h.paint[k // 2 * 8 + r][k % 2 * 8 + c]]
                            if v not in colors:
                                fail("%s: #%02x%02x%02x is not in its palette" % ((h.name,) + pal.rgb888(v)))
                            line.append(colors.index(v))
                        px.append(line)
                    if px == frames[0].tile(t):
                        s.bank1.pop(t, None)
                    else:
                        s.bank1[t] = px

            for t in h.tiles:
                attr_of[t] = slot | (8 if t in s.bank1 else 0)

        # a head's tile shows only in the mark cells, in its own colors
        for fi, f in enumerate(frames):
            m = f.bgmap()
            for y in range(18):
                for x in range(20):
                    if m[y][x] in heads and (x, y) not in self.cells:
                        fail("frame %d shows %s's tile %02X at cell %d,%d" % (fi, heads[m[y][x]].name, m[y][x], x, y))

        for y, row in enumerate(rows):
            for x, v in enumerate(row[:20]):
                if v & 8 and (x, y) not in self.cells and any(f.bgmap()[y][x] in heads for f in frames):
                    fail("cell %d,%d shows a head's tile from bank 1" % (x, y))

        # every attribute a mark cell can get, by the tile the game puts there
        self.cell_attrs = {c: {base[c[1]][c[0]]: s.attr[c[1]][c[0]]} for c in self.cells}
        drawn = pieces(baseline_rom(), self.group)
        for i, (px, py, w, h, tiles) in drawn.items():
            for r in range(h):
                for c in range(w):
                    x, y, t = px + c, py + r, tiles[r * w + c]
                    if (x, y) not in self.cells:
                        if t in heads:
                            fail("piece %02X draws a head outside the mark cells" % i)
                        continue
                    if t in heads:
                        a = attr_of[t]
                    elif t == base[y][x]:
                        a = s.attr[y][x]
                    else:
                        fail("piece %02X puts tile %02X at cell %d,%d, which shows %02X at first"
                             % (i, t, x, y, base[y][x]))
                    self.cell_attrs[(x, y)][t] = a

        if not any(v & 8 for row in rows for v in row[:20]):
            fail("the marks need the state's full tile copy in VRAM bank 1")

        shown = [list(p) for p in s.bg_colors]  # the palettes in the mark rows
        for slot, (colors, _, _) in raster.items():
            shown[slot] = list(colors)

        def looks(t, a):
            px = s.bank1.get(t, frames[0].tile(t)) if a & 8 else frames[0].tile(t)
            return [[shown[a & 7][v] for v in row] for row in px]

        # a tile that looks the same under every attribute its cell can have needs none written
        self.safe = {
            c: {t for t in v if len({str(looks(t, a)) for a in v.values()}) == 1}
            for c, v in self.cell_attrs.items()
        }

        # a position is where a head that borrows a slot (a raster) can show; the raster runs only
        # while one does. A position's first cell stands for it: every piece over it draws that cell
        borrowed = set(raster)
        rect = lambda px, py, w, h: {(px + c, py + r) for r in range(h) for c in range(w)} & self.cells
        shows = {
            i: frozenset(
                (x, y)
                for x, y in rect(px, py, w, h)
                if self.cell_attrs[(x, y)][tiles[(y - py) * w + x - px]] & 7 in borrowed
            )
            for i, (px, py, w, h, tiles) in drawn.items()
        }
        self.positions = sorted({c for c in shows.values() if c}, key=sorted)
        if len(self.positions) > 6 or any(
            a & b for k, a in enumerate(self.positions) for b in self.positions[k + 1 :]
        ):
            fail("the heads that borrow a slot need up to 6 positions that do not overlap")
        for i, (px, py, w, h, tiles) in drawn.items():
            for pos in self.positions:
                drawn_over = pos & rect(px, py, w, h)
                if drawn_over and (min(pos) not in drawn_over or (pos & shows[i] and not pos <= shows[i])):
                    fail("piece %02X draws over part of a position of a borrowing head" % i)

        # per cell: the bit of the position it stands for, and for each tile the game puts there
        # its attribute and flags
        self.cell_tables = {}
        for c, tiles in self.cell_attrs.items():
            k = next((k for k, p in enumerate(self.positions) if min(p) == c), None)
            entries = [
                (t, a, (MARK_WRITE if t not in self.safe[c] else 0) | (MARK_BORROWS if a & 7 in borrowed else 0))
                for t, a in sorted(tiles.items())
            ]
            if k is not None or any(f & MARK_WRITE for _, _, f in entries):
                self.cell_tables[c] = (0 if k is None else 1 << k, entries)

        self.sprites = self.over_sprites(s, fail)
        s.dx_marks = self
        s.raster_slots = raster
        set_raster(s)


    def over_sprites(self, s, fail):
        """-> [(cell, position bit, tile there, OBJ palette, 8x8 indexes)]: a sprite for each cell a
        head's over-paint covers, wherever the game can put that head; the engine checks the bit
        (a borrowing head's position) before reading the cell's shadow"""
        out = []
        for h in self.heads:
            if not h.over:
                continue
            o = h.over
            try:
                colors = floats.colors_of(s, o["palette"])
            except KeyError:
                fail("%s: no OBJ palette %s" % (h.name, o["palette"]))
            letters = {k: pal.rgb555(v) for k, v in o["letters"].items()}
            for k, t in enumerate(h.tiles):
                rows = [o["paint"][k // 2 * 8 + r][k % 2 * 8 : k % 2 * 8 + 8] for r in range(8)]
                if set("".join(rows)) <= {"."}:
                    continue
                px = []
                for row in rows:
                    line = []
                    for ch in row:
                        if ch != "." and letters[ch] not in colors:
                            fail(
                                "%s: OBJ palette %s lacks #%02x%02x%02x"
                                % ((h.name, o["palette"]) + pal.rgb888(letters[ch]))
                            )
                        line.append(0 if ch == "." else colors.index(letters[ch]) + 1)
                    px.append(line)

                # the rightmost first: the first miss mark's place, and the engine may have time for no more
                for c in sorted((c for c, v in self.cell_attrs.items() if t in v), reverse=True):
                    # a borrowing head's sprites wait for its position's bit; others show by the tile
                    pos = [1 << i for i, p in enumerate(self.positions) if c in p and h.borrow] + [0]
                    out.append((c, pos[0], t, o["palette"], px))

        return out


def baseline_rom():
    import baseline

    return baseline.current.rom


def set_raster(s):
    """s.dx_raster: the lines where the borrowed slots change, and the colors at the top"""
    slots = getattr(s, "raster_slots", {})
    if not slots:
        s.dx_raster = None
        return
    rows = s.attr[:18]
    top_rows = [r for _, rr, _ in slots.values() for r in rr]
    low = [
        y
        for slot, (_, _, cells) in slots.items()
        for y, row in enumerate(rows)
        if any(v & 7 == slot and (x, y) not in cells for x, v in enumerate(row[:20]))
    ]
    if not low:
        raise design.DesignError("%s: a borrowed slot shows nowhere" % s.name)
    if min(low) <= max(top_rows):
        raise design.DesignError(
            "%s: a borrowed slot's own cells (rows %d-%d) must lie below the rows that borrow it "
            "(%d-%d)" % (s.name, min(low), max(low), min(top_rows), max(top_rows))
        )

    state = romdata.NAMES.index(s.name)
    # a STAT routine HBlank takes two scanlines, and a few lines are spare for the interrupt's latency;
    # WriteList's chunks (in idle time, no latency) take two each too. Line A comes as late as it can,
    # so that it mostly finds the game's VBlank work done
    top_colors = {slot: colors for slot, (colors, _, _) in slots.items()}
    own = {slot: s.bg_colors[slot] for slot in slots}
    n_stat = max(len(event_pieces(top_colors, own)[0]), len(event_pieces(own, top_colors)[0]))
    n_list = max(len(split(event_list(top_colors, own))), len(split(event_list(own, top_colors))))
    lines = max(2 * n_stat + 4, 2 * n_list + 2)
    a = min(low) * 8 - lines
    b = (max(low) + 1) * 8
    first = max((max(top_rows) + 1) * 8, PAUSE_LINES if state in romdata.GAME_STATES else 0)
    if a < first or b + lines > LINES:
        raise design.DesignError("%s: no room for the raster's writes (lines %d, %d)" % (s.name, a, b))
    marks = getattr(s, "dx_marks", None)
    s.dx_raster = {
        "lines": (a, b),
        "writes": lines,
        "slots": {slot: colors for slot, (colors, _, _) in sorted(slots.items())},
        # a slot borrowed by cells that are not miss marks needs the raster all the time
        "always": any(not set(cells) <= (marks.cells if marks else set()) for _, _, cells in slots.values()),
    }


def set_pause_raster(s, slot, colors):
    """s.dx_raster for a pause bar shown in `slot` (designs.py): while the bar is out the slot holds
    `colors` above the bar's split and its own from there; without the bar, its own all the time"""
    low = [y for y, row in enumerate(s.attr[:18]) if any(v & 7 == slot for v in row[:20])]
    if not low:
        raise design.DesignError("%s: the pause bar's slot shows nowhere" % s.name)
    n = max(len(chunks(slot, colors, s.bg_colors[slot])), len(chunks(slot, s.bg_colors[slot], colors))) // 7
    lines = 2 * n + 4
    a, b = min(low) * 8 - lines, (max(low) + 1) * 8
    if a < PAUSE_LINES or b + lines > LINES:
        raise design.DesignError("%s: no room for the pause bar's raster (lines %d, %d)" % (s.name, a, b))
    s.dx_raster = {"lines": (a, b), "writes": lines, "slots": {slot: list(colors)}, "always": False, "pause": True}


def set_step_raster(s, steps):
    """s.dx_raster for colors that change at more than two lines, all the time. steps: [(line, {palette name: {index:
    "#rrggbb"}})], down the screen from line PAUSE_LINES: each step's colors show from its line on, until a later step
    changes them (the second palette of a step a line later); the last step's hold into the next frame. The compiled
    palettes become the first step's."""
    named = [(line, {(s.palette_index(name), i): pal.rgb555(h) for name, cs in parts.items() for i, h in cs.items()})
             for line, parts in steps]
    ends = [line for line, _ in named]

    # the last write is over before the VBlank, whose interrupt must not wait for it
    if ends != sorted(set(ends)) or ends[0] < PAUSE_LINES or ends[-1] + len(steps[-1][1]) > LINES:
        raise design.DesignError(
            "%s: a raster's steps go down the screen from line %d to %d" % (s.name, PAUSE_LINES, LINES - 1)
        )
    held = {}
    for _, colors in named:
        held.update(colors)
    if set(held) != set(named[0][1]):
        raise design.DesignError("%s: a raster's first step names every color a later one changes" % s.name)
    tops = {slot: list(s.bg_colors[slot]) for slot, _ in held}
    for (slot, i), c in held.items():
        tops[slot][i] = c
    shown, palettes = {slot: list(cs) for slot, cs in tops.items()}, []
    for line, colors in named:
        for (slot, i), c in colors.items():
            shown[slot][i] = c
        palettes.append((line, {slot: list(cs) for slot, cs in shown.items()}))
    for slot, cs in palettes[0][1].items():
        s.bg_colors[slot] = list(cs)
    s.dx_raster = {
        "lines": (ends[0], ends[1]), "writes": 2, "slots": tops, "always": True,
        "steps": [(line, sorted(colors.items())) for line, colors in named], "palettes": palettes,
    }


def top_colors(s):
    """the 8 BG palettes at the top of a frame while the raster runs (a borrowed slot holds the
    colors of the cells that borrow it)"""
    out = [list(p) for p in s.bg_colors]
    if getattr(s, "dx_raster", None):
        for slot, colors in s.dx_raster["slots"].items():
            out[slot] = list(colors)
    return out


def chunks(slot, colors, other):
    """the writes that turn palette `other` into `colors`, three colors at a time (half of them in
    each of two HBlanks): db BCPS, 6 bytes, ..."""
    differ = [i for i in range(4) if colors[i] != other[i]]
    starts = [] if not differ else [0] if differ[-1] <= 2 else [1] if differ[0] >= 1 else [0, 1]
    out = bytearray()
    for i in starts:
        out += bytes((0x80 | slot * 8 + i * 2,))
        for c in colors[i : i + 3]:
            out += bytes((c & 255, c >> 8))
    return out


RASTER_ALWAYS = 0x80  # the kinds of raster (attrs.inc)
RASTER_PAUSE = 0x40


def event_list(colors, other):
    """{slot: colors} from {slot: other} -> chunks for every borrowed slot, ending with 0"""
    return b"".join(chunks(slot, colors[slot], other[slot]) for slot in sorted(colors)) + b"\0"


def raster_lists(s):
    """-> (the top's list, the scene's list) for WriteList (attrs_engine.asm)"""
    own = {slot: s.bg_colors[slot] for slot in s.dx_raster["slots"]}
    return event_list(s.dx_raster["slots"], own), event_list(own, s.dx_raster["slots"])


PIECE = 7  # bytes a packed piece writes in one HBlank: ~32 of the 41 M-cycles of HBlank and mode 2
JUMP = 5  # M-cycles a packed piece spends moving BCPS to another run (dec l / ld [hl], n / inc l)


def event_pieces(colors, other):
    """-> ([(BCPS, bytes)], packed) for the STAT routine: the changed colors of adjacent slots as one
    auto-increment run, PIECE bytes an HBlank, when that takes fewer HBlanks than WriteList's chunks"""
    plain = split(event_list(colors, other))
    runs = []
    for slot in sorted(colors):
        differ = [i for i in range(4) if colors[slot][i] != other[slot][i]]
        if not differ:
            continue
        lo, hi = slot * 8 + differ[0] * 2, slot * 8 + differ[-1] * 2 + 2
        if runs and lo - runs[-1][1] <= 2:  # one unchanged color between is written too
            runs[-1][1] = hi
        else:
            runs.append([lo, hi])

    def data(lo, hi):
        out = []
        for o in range(lo, hi):
            c = colors[o // 8][o % 8 // 2]
            out.append(c >> 8 if o % 2 else c & 255)
        return bytes(out)

    pieces = []
    for lo, hi in runs:
        for at in range(lo, hi, PIECE):
            pieces.append((0x80 | at, data(at, min(at + PIECE, hi))))

    # runs apart in BCPS share an HBlank when their bytes and the jump between fit: a byte takes 3
    # M-cycles (ld [hl], n), a jump to a new BCPS 5 (dec l / ld [hl], n / inc l), PIECE bytes' worth
    # in all. A piece is then (BCPS, bytes, ((BCPS, bytes), ...)).
    joined, budget, cur = [], 3 * PIECE, None
    for lo, hi in runs:
        at = lo
        while at < hi:
            if cur is None:
                n = min(PIECE, hi - at)
                cur = [3 * n, [(at, at + n)]]
            else:
                n = min((budget - cur[0] - JUMP) // 3, hi - at)
                if n <= 0:
                    joined.append(cur[1])
                    cur = None
                    continue
                cur[0] += JUMP + 3 * n
                cur[1].append((at, at + n))

            at += n
            if cur[0] + JUMP + 3 > budget:
                joined.append(cur[1])
                cur = None

    if cur is not None:
        joined.append(cur[1])
    if len(joined) < min(len(pieces), len(plain)):
        return [
            (0x80 | segs[0][0], data(*segs[0]), tuple((0x80 | a, data(a, b)) for a, b in segs[1:]))
            for segs in joined
        ], True

    return (pieces, True) if len(pieces) < len(plain) else (plain, False)


def split(data):
    """a list from raster_lists -> [(BCPS, 6 bytes)]"""
    return [(data[k], data[k + 1 : k + 7]) for k in range(0, len(data) - 1, 7)]


def raster_routine(sa, sb, tops, scene, packed=(False, False)):
    """-> (assembly, size) of the state's STAT routine for WRAM bank 2. Its STAT comes on line A-1 (sa) and B-1 (sb):
    the first chunk goes into the armed line's HBlank, every later one into an HBlank of its own. hl = BCPS, then
    BCPD. tops, scene: [(BCPS, bytes)] (event_pieces); packed: (top, scene) are packed pieces, which wait for their
    HBlank inline, with no call or jump before the writes, and keep on BCPS's own count."""
    code = []

    def op(text, size):
        code.append((text, size))

    def label(name):
        code.append((".%s:" % name, 0))

    def chunk_bytes(chunk):
        for b in chunk[1]:
            op("ld [hl], $%02X" % b, 2)
        for idx, data in chunk[2] if len(chunk) > 2 else ():
            op("dec l", 1)
            op("ld [hl], $%02X" % idx, 2)
            op("inc l", 1)
            for b in data:
                op("ld [hl], $%02X" % b, 2)

    def end(chunk):
        idx, data = (chunk[2][-1] if len(chunk) > 2 and chunk[2] else chunk[:2])
        return idx + len(data)

    def rest(chunks):
        for idx, data in chunks[1:]:
            op("dec l", 1)
            op("ld [hl], $%02X" % idx, 2)
            op("inc l", 1)
            op("call .fresh", 3)
            chunk_bytes((idx, data))

    def wait_open(tag):
        # a line being drawn, then its HBlank; or at once in VBlank
        label(tag + "_draw")
        op("ldh a, [rSTAT]", 2)
        op("and 3", 2)
        op("cp 1", 2)
        op("jr z, .%s_bytes" % tag, 2)
        op("cp 3", 2)
        op("jr nz, .%s_draw" % tag, 2)
        label(tag + "_open")
        op("ldh a, [rSTAT]", 2)
        op("and 3", 2)
        op("jr nz, .%s_open" % tag, 2)
        label(tag + "_bytes")

    def rest_packed(tag, chunks):
        at = end(chunks[0])
        for k, chunk in enumerate(chunks[1:]):
            idx = chunk[0]
            if idx != at:
                op("dec l", 1)
                op("ld [hl], $%02X" % idx, 2)
                op("inc l", 1)
            wait_open("%s_%d" % (tag, k + 1))
            chunk_bytes(chunk)
            at = end(chunk)

    def first(name, chunks):
        label(name)
        op("ld [hl], $%02X" % chunks[0][0], 2)
        op("inc l", 1)

    def late_draw(tag, vblank):
        # a late packed list: the next line's drawing, then on into the armed line's poll, so the
        # jump comes before the HBlank and not between it and the writes
        label(tag + "_late_draw")
        op("ldh a, [rSTAT]", 2)
        op("and 3", 2)
        if vblank:
            op("cp 1", 2)
            op("jr z, .%s_bytes" % tag, 2)
        op("cp 3", 2)
        op("jr nz, .%s_late_draw" % tag, 2)

    def jump(target):
        back = sum(size for _, size in code[code.index((".%s:" % target, 0)) :]) + 2
        op("jr .%s" % target, 2) if back <= 128 else op("jp .%s" % target, 3)

    packed_top, packed_scene = packed
    op("push hl", 1)
    op("ld hl, rBCPS", 3)
    op("ldh a, [rLY]", 2)
    op("cp %d" % sa, 2)
    op("jr nz, .other", 2)

    # line A-1's STAT; it comes in mode 2, the routine is here by its end at the latest
    first("scene_now", scene)
    label("scene_hblank")
    op("ldh a, [rSTAT]", 2)
    op("and 3", 2)
    op("jr nz, .scene_hblank", 2)
    label("scene_bytes")
    chunk_bytes(scene[0])
    rest_packed("scene", scene) if packed_scene else rest(scene)
    op("ldh a, [rLY]", 2)
    op("inc a", 1)
    op("cp %d" % sb, 2)
    op("jr nc, .top_wait", 2)
    op("ld a, %d" % sb, 2)
    op("ldh [rLYC], a", 2)
    op("pop hl", 1)
    op("ret", 1)
    label("top_wait")  # line B-1 is here or next: the top's colors once it is drawn
    op("ldh a, [rLY]", 2)
    op("cp %d" % sb, 2)
    op("jr c, .top_wait", 2)
    op("jr .top_late", 2)
    label("other")
    op("jr c, .above", 2)
    op("cp %d" % sb, 2)
    op("jr z, .top_now", 2)
    op("jr c, .scene_late", 2)
    op("cp LINES", 2)
    op("jr c, .top_late", 2)
    op("call .arm_a", 3)  # VBlank: line 0's STAT, which comes in line 153
    first("top_late", tops)

    if packed_top:
        late_draw("top", True)
        op("jr .top_hblank", 2)
    else:
        op("call .fresh", 3)
        op("jr .top_bytes", 2)

    first("top_now", tops)
    label("top_hblank")
    op("ldh a, [rSTAT]", 2)
    op("and 3", 2)
    op("jr nz, .top_hblank", 2)
    label("top_bytes")
    chunk_bytes(tops[0])
    rest_packed("top", tops) if packed_top else rest(tops)
    op("pop hl", 1)
    op("ret", 1)
    first("scene_late", scene)

    if packed_scene:
        late_draw("scene", False)  # lines A-1 to B-1: never in VBlank
        jump("scene_hblank")
    else:
        op("call .fresh", 3)
        # a long scene list (DK Jr.'s brown head in Fire's borrowed slot) puts .scene_bytes out of jr's reach
        jump("scene_bytes")

    label("above")  # the pause bar's split, or line 0's
    op("call .arm_a", 3)
    op("pop hl", 1)
    op("ret", 1)
    label("arm_a")  # line A-1 next, and in the frames after while the pause bar is away
    op("ld a, %d" % sa, 2)
    op("ldh [rLYC], a", 2)
    op("ldh a, [hScrollY]", 2)
    op("and a", 1)
    op("ret nz", 1)
    op("ld a, %d" % sa, 2)
    op("ld [wPauseLine], a", 3)
    op("ret", 1)
    label("fresh")  # a whole HBlank: a line being drawn, then its end; or VBlank
    op("ldh a, [rSTAT]", 2)
    op("and 3", 2)
    op("cp 1", 2)
    op("ret z", 1)
    op("cp 3", 2)
    op("jr nz, .fresh", 2)
    label("fresh_end")
    op("ldh a, [rSTAT]", 2)
    op("and 3", 2)
    op("jr nz, .fresh_end", 2)
    op("ret", 1)
    text = "".join(t + "\n" if t.endswith(":") else "    %s\n" % t for t, _ in code)

    return text, sum(size for _, size in code)


def pause_routine(sb, top, low):
    """-> (assembly, size) of the STAT routine for a pause bar in a borrowed slot (set_pause_raster).
    Its STAT is the bar's split, and line B-1 (sb) after it; the game's VBlank handler arms the split
    again each frame. hl = BCPS, then BCPD."""
    code = []

    def op(text, size):
        code.append(("    %s" % text, size))

    def label(name):
        code.append((".%s:" % name, 0))

    def chunk_list(data):
        for idx, colors in split(data):
            op("ld [hl], $%02X" % idx, 2)
            op("inc l", 1)
            op("call .fresh", 3)
            for c in colors:
                op("ld [hl], $%02X" % c, 2)
            op("dec l", 1)

    op("push hl", 1)
    op("push bc", 1)
    op("ld hl, rBCPS", 3)
    op("ld b, %d" % sb, 2)  # line B-1 is armed after the scene's colors
    op("ldh a, [hScrollY]", 2)
    op("and a", 1)
    op("jr nz, .bar", 2)

    # the bar has gone: the slot keeps the scene's colors, STAT goes off as the game has it
    op("ldh a, [rIE]", 2)
    op("and ~2", 2)
    op("ldh [rIE], a", 2)
    op("ld b, 0", 2)
    op("jr .scene", 2)
    label("bar")
    op("ldh a, [rLY]", 2)
    op("cp LINES", 2)
    op("jr nc, .scene", 2)  # line 0's STAT, which comes in line 153
    op("cp %d" % sb, 2)
    op("jr nc, .top", 2)
    label("scene")  # the bar's split: the scene's colors before the slot's own rows
    chunk_list(low)
    op("ld a, b", 1)
    op("and a", 1)
    op("jr z, .done", 2)
    op("ldh [rLYC], a", 2)
    op("jr .done", 2)
    label("top")  # the bar's colors for the next frame
    chunk_list(top)
    label("done")
    op("pop bc", 1)
    op("pop hl", 1)
    op("ret", 1)
    label("fresh")  # a whole HBlank: a line being drawn, then its end; or VBlank
    op("ldh a, [rSTAT]", 2)
    op("and 3", 2)
    op("cp 1", 2)
    op("ret z", 1)
    op("cp 3", 2)
    op("jr nz, .fresh", 2)
    label("fresh_end")
    op("ldh a, [rSTAT]", 2)
    op("and 3", 2)
    op("jr nz, .fresh_end", 2)
    op("ret", 1)

    return "".join(t + "\n" for t, _ in code), sum(size for _, size in code)


def step_routine(steps):
    """-> (assembly, size) of the STAT routine for set_step_raster. steps: [(line, [((slot, index), color)])]. A step's
    STAT comes two lines before it (the routine starts near the end of a line's drawing), and its writes go in from the
    next line's HBlank on, one slot an HBlank; the game's VBlank handler arms the first one again each frame.
    hl = BCPS, then BCPD."""
    code = []

    def op(text, size):
        code.append(("    %s" % text, size))

    def label(name):
        code.append((".%s:" % name, 0))

    def write(tag, line, colors):
        label(tag + "_line")
        op("ldh a, [rLY]", 2)
        op("cp %d" % (line - 1), 2)
        op("jr c, .%s_line" % tag, 2)
        for slot in sorted({slot for (slot, _), _ in colors}):
            label("%s_%d_draw" % (tag, slot))  # a line being drawn, then its HBlank; or at once in VBlank
            op("ldh a, [rSTAT]", 2)
            op("and 3", 2)
            op("cp 1", 2)
            op("jr z, .%s_%d_open" % (tag, slot), 2)
            op("cp 3", 2)
            op("jr nz, .%s_%d_draw" % (tag, slot), 2)
            label("%s_%d_hblank" % (tag, slot))
            op("ldh a, [rSTAT]", 2)
            op("and 3", 2)
            op("jr nz, .%s_%d_hblank" % (tag, slot), 2)
            label("%s_%d_open" % (tag, slot))

            for (_, i), c in ((k, c) for k, c in colors if k[0] == slot):
                op("ld [hl], $%02X" % (0x80 | slot * 8 + i * 2), 2)
                op("inc l", 1)
                op("ld [hl], $%02X" % (c & 255), 2)
                op("ld [hl], $%02X" % (c >> 8), 2)
                op("dec l", 1)

    armed = [line - 2 for line, _ in steps]
    op("push hl", 1)
    op("ld hl, rBCPS", 3)
    op("ldh a, [rLY]", 2)
    op("cp %d" % armed[0], 2)
    op("jp c, .above", 3)
    for k in range(1, len(steps)):
        op("cp %d" % armed[k], 2)
        op("jp c, .step_%d" % (k - 1), 3)
    op("cp LINES", 2)
    op("call nc, .above_all", 3)  # line 0's STAT, which comes in line 153
    write("last", *steps[-1])
    op("pop hl", 1)
    op("ret", 1)
    for k, (line, colors) in enumerate(steps[:-1]):
        label("step_%d" % k)
        op("ld a, %d" % armed[k + 1], 2)
        op("ldh [rLYC], a", 2)
        write("step_%d" % k, line, colors)
        op("pop hl", 1)
        op("ret", 1)

    label("above")  # the pause bar's split
    op("pop hl", 1)
    label("above_all")  # the first step next, and in the frames after while the pause bar is away
    op("ld a, %d" % armed[0], 2)
    op("ldh [rLYC], a", 2)
    op("ldh a, [hScrollY]", 2)
    op("and a", 1)
    op("ret nz", 1)
    op("ld a, %d" % armed[0], 2)
    op("ld [wPauseLine], a", 3)
    op("ret", 1)

    return "".join(t + "\n" for t, _ in code), sum(size for _, size in code)


def raster_asm(state, s):
    """-> (assembly, size): the state's raster info (the line of its first STAT, the one before B; its kind; its
    lists in ROM), then its routine for WRAM bank 2, which StateExtras copies there"""
    a, b = s.dx_raster["lines"]
    top, low = raster_lists(s)
    first = a - 1
    if s.dx_raster.get("pause"):
        routine, size = pause_routine(b - 1, top, low)
        kind = RASTER_PAUSE
    elif s.dx_raster.get("steps"):
        routine, size = step_routine(s.dx_raster["steps"])
        kind = RASTER_ALWAYS
        first = a - 2
    else:
        own = {slot: s.bg_colors[slot] for slot in s.dx_raster["slots"]}
        tops, top_packed = event_pieces(s.dx_raster["slots"], own)
        scene, scene_packed = event_pieces(own, s.dx_raster["slots"])
        routine, size = raster_routine(a - 1, b - 1, tops, scene, (top_packed, scene_packed))
        kind = RASTER_ALWAYS if s.dx_raster["always"] else 0

    if size > 255:
        raise design.DesignError("%s: the raster's routine takes %d bytes" % (s.name, size))
    text = (
        "RasterInfo_{n}:\n    db {sa}, {sb}, {kind}\n    dw RasterTop_{n}, RasterScene_{n}\n"
        "    db {size}\n"
        'LOAD UNION "dx raster", WRAMX[wRaster], BANK[RASTER_WRAM_BANK]\n'
        "RasterW_{n}:\n{routine}"
        "ENDL\n"
        "ASSERT @ - RasterInfo_{n} == 8 + {size}, \"raster routine size\"\n"
        "RasterTop_{n}:\n{top}RasterScene_{n}:\n{low}"
    ).format(
        n=state, sa=first, sb=b - 1, size=size, routine=routine, top=dbs(top), low=dbs(low), kind=kind
    )
    return text, 8 + size + len(top) + len(low)


def state_asm(state, s):
    """-> (labels for the record's two words, assembly, size) for a state's marks and raster"""
    text, size, labels = [], 0, ["0", "0"]
    raster = "RasterInfo_%d" % state if getattr(s, "dx_raster", None) else "0"
    marks = getattr(s, "dx_marks", None)
    if marks is not None and marks.cell_tables:
        labels[0] = "Marks_%d" % state
        numbers = over_numbers(s)
        own = [(tile_address(t), px) for t, px in sorted(own_tiles(s).items())]
        own += [(0x8000 + n * 16, px) for n, px in numbers.values()]
        sprites = "MarkSprites_%d" % state if numbers else "0"
        xs, ys = sorted({x for x, _ in marks.cells}), sorted({y for _, y in marks.cells})
        x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]
        w = x1 - x0 + 1

        # header: dw tiles, raster info, sprites; db first and last column, first and last row,
        # width; then a word per cell of the rectangle, row by row
        text.append(
            "Marks_%d:\n    dw MarkTiles_%d, %s, %s\n    db %d, %d, %d, %d, %d\n"
            % (state, state, raster, sprites, x0, x1, y0, y1, w)
        )
        cells = [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]
        text.append(
            "".join(
                "    dw %s\n" % ("MarkCell_%d_%d_%d" % (state, x, y) if (x, y) in marks.cell_tables else "0")
                for x, y in cells
            )
        )
        size += 11 + 2 * len(cells)

        # their addresses, then their bytes on a 16-byte boundary for a general DMA each
        text.append("MarkTiles_%d:\n    db %d\n    dw MarkTileData_%d\n" % (state, len(own), state))
        text.append("".join("    dw $%04X\n" % a for a, _ in own))
        text.append("    ds ALIGN[4], $FF\nMarkTileData_%d:\n" % state)
        text.append("".join(dbs(tile_bytes(px)) for _, px in own))
        size += 3 + 2 * len(own) + 15 + 16 * len(own)
        if numbers:
            # dw the byte that counts the misses; per sprite: db position bit; dw the cell's shadow; db
            # the head's tile there; OAM bytes
            if not marks.misses:
                raise design.DesignError("%s: sprites over the heads need the game's count of misses" % s.name)
            text.append("MarkSprites_%d:\n    dw $%04X\n    db %d\n" % (state, marks.misses, len(marks.sprites)))
            for (x, y), bit, t, name, px in marks.sprites:
                n = numbers[(t, name)][0]
                text.append(
                    "    db $%02X\n    dw $%04X\n    db $%02X, %d, %d, $%02X, $%02X\n"
                    % (bit, SHADOW + 32 * y + x, t, 16 + 8 * y, 8 + 8 * x, n, sprite_attr(s, name))
                )
            size += 3 + 8 * len(marks.sprites)

        # per cell: the position bit it stands for; per tile: the attribute, MARK_* flags
        for (x, y), (mask, entries) in sorted(marks.cell_tables.items()):
            text.append("MarkCell_%d_%d_%d:\n    db $%02X, %d\n" % (state, x, y, mask, len(entries)))
            text.append("".join("    db $%02X, $%02X, %d\n" % e for e in entries))
            size += 2 + 3 * len(entries)

    if raster != "0":
        labels[1] = raster
        asm, n = raster_asm(state, s)
        text.append(asm)
        size += n

    return labels, "".join(text), size


def own_tiles(s):
    """-> {tile: pixels}: the heads' copies in VRAM bank 1, which the marks' own code writes (not
    the engine's list, which counts to 255)"""
    marks = getattr(s, "dx_marks", None)
    if marks is None:
        return {}
    return {t: s.bank1[t] for t in marks.tiles() if t in s.bank1}


def sprite_attr(s, name):
    """a mark sprite's OAM attribute: its palette's slot once the slots are assigned (a floating
    palette's fallback, marked), from VRAM bank 1"""
    fallback = floats.fallback_slots(s)
    if name in fallback:
        return fallback[name] | floats.FLOAT_MARK | 8
    return floats.slot_of(s, floats.colors_of(s, name)) | 8


def over_numbers(s):
    """-> {(head tile, OBJ palette): (bank-1 sprite tile number, 8x8 indexes)} for the marks'
    sprites: numbers no sprite of the state uses in bank 1, 00-7F first (the background never
    shows those), then 80-FF the background doesn't read from bank 1"""
    from sprites import bg_bank1_tiles

    marks = getattr(s, "dx_marks", None)
    if not getattr(marks, "sprites", None):
        return {}
    bg = bg_bank1_tiles(s)
    out = {}
    free = [
        n
        for n in list(range(0x7F, -1, -1)) + list(range(0xFF, 0x7F, -1))
        if n not in s.obj_bank1 and n not in getattr(s, "companion_tiles", {})
        and n not in getattr(s, "cell_tiles", {}) and (n < 0x80 or n not in bg)
    ]
    for _, _, t, name, px in getattr(marks, "sprites", []):
        if (t, name) not in out:
            if not free:
                raise design.DesignError("%s: no free bank-1 sprite tile for a mark's sprite" % s.name)
            out[(t, name)] = (free.pop(0), px)

    return out


def tile_address(n):
    """VRAM address of BG tile n; every state shows BG tiles from $8800 (LCDC bit 4 clear)"""
    return 0x8000 + n * 16 if n >= 128 else 0x9000 + n * 16


def dbs(data):
    return "".join(
        "    db " + ", ".join("$%02X" % v for v in data[i : i + 16]) + "\n"
        for i in range(0, len(data), 16)
    )


def expect(s):
    """the state's marks and raster for expect.json"""
    out = {}
    marks = getattr(s, "dx_marks", None)
    if marks is not None:
        out["marks"] = {
            "%d,%d" % c: {"%02X" % t: a for t, a in sorted(v.items())}
            for c, v in sorted(marks.cell_attrs.items())
        }
        out["mark_group"] = marks.group
        out["mark_heads"] = sorted("%02X" % t for t in marks.tiles())
        out["mark_safe"] = {"%d,%d" % c: sorted("%02X" % t for t in v) for c, v in sorted(marks.safe.items())}
        out["mark_positions"] = [sorted([x, y] for x, y in p) for p in marks.positions]
        numbers = over_numbers(s)
        out["mark_sprites"] = [
            {
                "cell": [x, y],
                "head_tile": "%02X" % t,
                "oam": [16 + 8 * y, 8 + 8 * x, numbers[(t, name)][0], sprite_attr(s, name)],
                "bytes": tile_bytes(numbers[(t, name)][1]).hex(),
            }
            for (x, y), _, t, name, _ in getattr(marks, "sprites", [])
        ]

    if getattr(s, "dx_raster", None):
        out["raster"] = {
            "lines": list(s.dx_raster["lines"]),
            "writes": s.dx_raster["writes"],
            "always": s.dx_raster["always"],
            "pause": s.dx_raster.get("pause", False),
            "slots": {str(k): v for k, v in s.dx_raster["slots"].items()},
            "steps": [[line, {str(k): v for k, v in cs.items()}] for line, cs in s.dx_raster.get("palettes", [])],
        }

    return out
