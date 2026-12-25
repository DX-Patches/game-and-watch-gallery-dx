"""Sprites over figures the game draws as background blocks (Yoshi in Manhole Modern), for the
colors those cells cannot hold. The game draws such a figure with the block drawer at 00:1AB4
(table d, block e); the engine finds the last block of each of two channels (EngineScan), and every
frame src/overlay.asm appends that block's sprites to the shadow OAM after the game's own.

Their tiles are loaded with the screen, so a new pose costs a frame no more than an old one.

Design modules in design/*_overlay.py give OVERLAYS = [Overlay(...)] (and SCREENS = [])."""

import collections, copy, glob, importlib.util, itertools, os

from rombuild import db, tile_bytes
import romdata

HERE = os.path.dirname(os.path.abspath(__file__))
OAM_Y, OAM_X = 16, 8
FLIP_X, FLIP_Y = 0x20, 0x40
VRAM_BANK1 = 0x08


class Channel:
    """blocks: the block numbers this channel draws. base: the block whose cells are the empty
    figure (the composite of a block is base + block), or None for the screen's own map."""

    def __init__(self, name, blocks, base=None):
        self.name, self.blocks, self.base = name, list(blocks), base


class Overlay:
    """state: the screen's name. table: the block table (d at 00:1AB4). channels: Channel list,
    blocks in increasing order and the first channel's first block lowest. colors: {channel: {role: color}}.
    roles(screen, pristine, frame, changed, block) -> {(x, y): role} for one block's composite
    frame (changed: the cells whose tile differs from the pristine map). drawn: the game's own
    bytes that name the blocks it draws in play (EngineScan): Drawn."""

    def __init__(self, state, table, channels, colors, roles, drawn):
        self.state, self.table, self.channels = state, table, channels
        self.colors, self.roles, self.drawn = colors, roles, drawn


class Drawn:
    """pose: the WRAM byte with the first channel's block. place, step: the bytes that say which of the second
    one's lists it goes through and which of its blocks comes next (0: it is away); lists: (bank, address)
    of the pointers to them, FF at the end of each; unsure: a step the game skips ahead to, without drawing the one
    before it"""

    STEPS = 32

    def __init__(self, pose, place, step, lists, places, unsure):
        self.pose, self.place, self.step, self.unsure = pose, place, step, unsure
        self.lists, self.places = lists, places

    def table(self, rom):
        """-> STEPS bytes a place: its blocks in order"""
        bank, at = self.lists
        out = b""
        for k in range(self.places):
            p, blocks = rom.u16(bank, at + 2 * k), []
            while rom.u8(bank, p + len(blocks)) != 0xFF:
                blocks.append(rom.u8(bank, p + len(blocks)))
            if len(blocks) > self.STEPS:
                raise SystemExit("overlay: a list of %d blocks" % len(blocks))
            out += bytes(blocks).ljust(self.STEPS, b"\xff")
        return out


def load():
    out = []
    for path in sorted(glob.glob(os.path.join(HERE, "design", "*_overlay.py"))):
        spec = importlib.util.spec_from_file_location("overlay_" + os.path.basename(path)[:-3], path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        out += mod.OVERLAYS
    return out


def block_record(rom, table, e):
    """-> (map address, width, height, tiles row by row) of block e of table d"""
    entry = romdata.BLOCK_TABLES + 3 * table
    ptr, bank = rom.u16(0, entry), rom.u8(0, entry + 2)
    rec = rom.u16(bank, ptr + 2 * e)
    w, h, at = rom.u8(bank, rec), rom.u8(bank, rec + 1), rom.u16(bank, rec + 2)
    return at, w, h, [rom.u8(bank, rec + 4 + k) for k in range(w * h)]


def block_cells(rom, table, e):
    """-> {(x, y): tile} that block e of table d writes to the map at $9800"""
    at, w, _, tiles = block_record(rom, table, e)
    x0, y0 = at % 32, (at - 0x9800) // 32
    return {(x0 + k % w, y0 + k // w): t for k, t in enumerate(tiles)}


def with_cells(frame, cells):
    """a copy of `frame` whose map shows `cells` {(x, y): tile}"""
    out = copy.copy(frame)
    out.__dict__.pop("cache", None)
    vram = bytearray(frame.vram)
    base = 0x1C00 if frame.io[0x40] & 8 else 0x1800
    for (x, y), t in cells.items():
        vram[base + y * 32 + x] = t
    out.vram = bytes(vram)
    return out


def index_at(frame, m, x, y):
    return frame.tile(m[y // 8][x // 8])[y % 8][x % 8]


def shown(screen, frame, m, x, y):
    """the color (RGB555) the compiled screen's background has at a pixel of `frame`"""
    t, a = m[y // 8][x // 8], screen.attr[y // 8][x // 8]
    tile = screen.bank1.get(t) if a & 8 else None
    return screen.bg_colors[a & 7][(tile or frame.tile(t))[y % 8][x % 8]]


def enclosed(frame, m, changed):
    """index-0 pixels of the changed cells that no pixel of an unchanged cell reaches through pixels
    of index 0 or 2 (4-connected): the paper an outline encloses. A one-cell margin around the
    changed cells is searched."""
    xs = [x for x, _ in changed]
    ys = [y for _, y in changed]
    x0, x1 = max(min(xs) - 1, 0) * 8, min(max(xs) + 2, 20) * 8
    y0, y1 = max(min(ys) - 1, 0) * 8, min(max(ys) + 2, 18) * 8
    inside = lambda x, y: x0 <= x < x1 and y0 <= y < y1
    front = [
        (x, y)
        for y in range(y0, y1)
        for x in range(x0, x1)
        if (x // 8, y // 8) not in changed or x in (x0, x1 - 1) or y in (y0, y1 - 1)
    ]
    reached = set()

    while front:
        nxt = []
        for x, y in front:
            if not inside(x, y) or (x, y) in reached or index_at(frame, m, x, y) in (1, 3):
                continue
            reached.add((x, y))
            nxt += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
        front = nxt

    return {
        (x, y)
        for cx, cy in changed
        for y in range(cy * 8, cy * 8 + 8)
        for x in range(cx * 8, cx * 8 + 8)
        if index_at(frame, m, x, y) == 0 and (x, y) not in reached
    }


def components(pixels):
    """8-connected groups of a pixel set"""
    left, out = set(pixels), []
    while left:
        todo = [left.pop()]
        group = set(todo)
        while todo:
            x, y = todo.pop()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if (x + dx, y + dy) in left:
                        left.remove((x + dx, y + dy))
                        group.add((x + dx, y + dy))
                        todo.append((x + dx, y + dy))
        out.append(group)
    return out


def pack(pixels):
    """{(x, y): index} -> [(x, y, 8x8 indexes)]: boxes over every pixel in bands of 8 lines that
    do not overlap, so a line meets only its band's boxes. The band starts are searched for the
    fewest boxes on a line (sprites past 10 on a line are not drawn), then the fewest in all."""
    rows = collections.defaultdict(list)
    for x, y in pixels:
        rows[y].append(x)
    ys = sorted(rows)

    def across(y0):
        """the boxes of the band at y0, left to right, each starting at the first pixel left"""
        xs = sorted(x for y in range(y0, y0 + 8) for x in rows.get(y, ()))
        starts = []
        for x in xs:
            if not starts or x >= starts[-1] + 8:
                starts.append(x)
        return starts

    best = {}

    def cover(k):
        """the best bands for rows ys[k:] -> ((most on a line, boxes), [band starts])"""
        if k == len(ys):
            return (0, 0), []
        if k not in best:
            options = []
            for y0 in range(ys[k] - 7, ys[k] + 1):
                n = len(across(y0))
                nxt = next((j for j in range(k, len(ys)) if ys[j] >= y0 + 8), len(ys))
                (most, total), bands = cover(nxt)
                options.append(((max(most, n), total + n), [y0] + bands))
            best[k] = min(options)
        return best[k]

    boxes = []
    for y0 in cover(0)[1]:
        for x0 in across(y0):
            tile = tuple(
                tuple(pixels.get((x0 + c, y0 + r), 0) for c in range(8)) for r in range(8)
            )
            boxes.append((x0, y0, tile))

    return boxes


def from_right(pixels):
    """pack, with the boxes placed from the right"""
    boxes = pack({(-x, y): v for (x, y), v in pixels.items()})
    return [(-x - 7, y, flipped(tile, FLIP_X)) for x, y, tile in boxes]


def flipped(tile, attr):
    rows = tile[::-1] if attr & FLIP_Y else tile
    return tuple(r[::-1] if attr & FLIP_X else r for r in rows)


class Tiles:
    """distinct tiles, each also standing for its flips"""

    def __init__(self):
        self.list, self.seen = [], {}

    def missing(self, tiles):
        """how many of these tiles are new"""
        return sum(not any(flipped(t, a) in self.seen for a in (0, FLIP_X, FLIP_Y, FLIP_X | FLIP_Y)) for t in tiles)

    def add(self, tile):
        """-> (index, flip attribute bits) that draw `tile`"""
        for attr in (0, FLIP_X, FLIP_Y, FLIP_X | FLIP_Y):
            if flipped(tile, attr) in self.seen:
                return self.seen[flipped(tile, attr)], attr
        self.seen[tile] = len(self.list)
        self.list.append(tile)
        return len(self.list) - 1, 0


class Compiled:
    """per channel: {block: [(oam y, oam x, tile index, flips)]}; the tiles; per block the role
    pixels (for pictures/checks)"""

    def __init__(self, ov, state):
        self.overlay, self.state = ov, state
        self.entries, self.tiles, self.pixels, self.composites = {}, [], {}, {}


def compile_overlay(ov, rom, screen, state):
    """the sprites of every block of every channel, from the design's roles"""
    pristine = screen.frames[0]
    pm = pristine.bgmap()
    out = Compiled(ov, state)
    tiles = Tiles()
    out.tiles = tiles.list

    for ch in ov.channels:
        color_index = palette_indexes(ov, screen, ch)
        out.entries[ch.name] = {}
        for e in ch.blocks:
            cells = dict(block_cells(rom, ov.table, ch.base)) if ch.base is not None else {}
            cells.update(block_cells(rom, ov.table, e))
            frame = with_cells(pristine, cells)
            m = frame.bgmap()
            changed = {c for c, t in cells.items() if pm[c[1]][c[0]] != t}
            px = ov.roles(screen, pristine, frame, changed, e) if changed else {}
            px = {q: r for q, r in px.items() if shown(screen, frame, m, *q) != rgb15(ov.colors[ch.name][r])}
            out.pixels[(ch.name, e)] = px
            out.composites[(ch.name, e)] = cells
            indexed = {q: color_index[r] for q, r in px.items()}

            # packed from its right a pose facing the other way gets the first one's tiles, flipped
            boxes = min((pack(indexed), from_right(indexed)), key=lambda b: (len(b), tiles.missing(t for _, _, t in b)))
            red = color_index.get("red")
            drawn = lambda box: sum((v > 0) + (v == red) for row in box[2] for v in row)
            rows = []

            # the fullest first, a red pixel for two, as the cells have none: an OAM that runs out drops the rest
            for x, y, tile in sorted(boxes, key=drawn, reverse=True):
                n, flips = tiles.add(tile)
                rows.append((y + OAM_Y, x + OAM_X, n, flips))
            out.entries[ch.name][e] = rows

    return out


def palette_indexes(ov, screen, ch):
    """{role: color index} in the OBJ slot of the state that holds every color of the channel"""
    slot = overlay_slot(ov, screen, ch)
    colors = [c for c in screen.obj_colors[slot]]
    return {role: colors.index(rgb15(c), 1) for role, c in ov.colors[ch.name].items()}


def rgb15(color):
    v = int(color.lstrip("#"), 16)
    r, g, b = v >> 16, v >> 8 & 255, v & 255
    return (r >> 3) | (g >> 3) << 5 | (b >> 3) << 10


def overlay_slot(ov, screen, ch):
    want = {rgb15(c) for c in ov.colors[ch.name].values()}
    for slot, colors in enumerate(screen.obj_colors):
        if want <= set(colors[1:]):
            return slot
    raise SystemExit(
        "%s overlay: no OBJ palette of the screen holds %s; give one of its palettes these colors"
        % (ov.state, " ".join(sorted(ov.colors[ch.name].values())))
    )


def allocate(c, used):
    """-> a bank-1 sprite tile number for each of the overlay's tiles, from 00-7F (the background never shows
    those from $8000) minus `used`"""
    free = [t for t in range(0x80) if t not in used]
    if len(c.tiles) > len(free):
        raise SystemExit(
            "%s overlay: %d bank-1 sprite tiles wanted, %d are free" % (c.overlay.state, len(c.tiles), len(free))
        )
    return free[: len(c.tiles)]


NONE = dict(OVL_STATE=255, OVL_FIRST=0, OVL_COUNT=0, OVL_POSE=0, OVL_STEP=0)

def sum_cells(same, w):
    """same: one width's blocks [w, h, block, tiles, offset], taller first. -> the fewest cells (row,
    column) within the rows they all have whose tiles' sum (mod 256) differs between any two of the
    same height (blocks of other heights the last row's count tells apart), or None"""
    rows = min(c[1] for c in same)
    cells = [(r, col) for r in range(rows) for col in range(w)]
    for n in range(1, 5):
        for pick in itertools.combinations(cells, n):
            seen = set()
            for c in same:
                k = (c[1], sum(c[3][r * w + col] for r, col in pick) & 0xFF)
                if k in seen:
                    break
                seen.add(k)
            else:
                return list(pick)
    return None


def match_inc(rom, ov, state, up, st):
    """-> overlay_match.inc for the data banks' engine: how each channel's blocks look in the game's
    VBlank queue (one mode-0 entry per row, rows (3 + w) bytes apart), found by their first row's map
    address and a few probes: bytes at offsets from the first entry's start that only that block
    has there, and the last row's address and count."""
    out = ["DEF MATCH_STATE EQU $%02X\n" % state]
    if ov is None:
        out += [
            "DEF MATCH_FIRST EQU 0\nDEF MATCH_SPLIT EQU 0\nDEF MATCH_BASE EQU $FF\nDEF MATCH_STRIDE EQU 0\n",
            "DEF MATCH_BASE_HI EQU 0\nDEF MATCH_BASE_LO EQU 0\nDEF MATCH_BASE_W EQU 0\n",
            "DEF MATCH_POSE EQU 0\nDEF MATCH_PLACE EQU 0\nDEF MATCH_STEP EQU 0\nDEF MATCH_STEP_UNSURE EQU 0\n"
            "MatchSteps:\n",
            "DEF MATCH_COUNT EQU 0\nMatchLo98:\nMatchLo99:\nMatchGroups:\nMatchByBlock:\n",
        ]
        return "".join(out)

    bdest, bw, bh, _ = block_record(rom, ov.table, up.base) if up.base is not None else (0, 0, 0, [])
    groups = {}
    for ch in ov.channels:
        for e in ch.blocks:
            dest, w, h, numbers = block_record(rom, ov.table, e)
            dr, dc = (dest - bdest) // 32, (dest - bdest) % 32
            inside = ch is up and e != up.base and bw and dest >= bdest and dc + w <= bw and dr + h <= bh
            offset = dr * (3 + bw) + dc if inside else 0xFF
            if inside and offset >= 0xFF:
                raise SystemExit("overlay: block %02X lies too far into the base's queue rows" % e)
            groups.setdefault(dest, []).append([w, h, e, numbers, offset])

    out.append("DEF MATCH_FIRST EQU $%02X\nDEF MATCH_SPLIT EQU $%02X\n" % (up.blocks[0], st.blocks[0]))
    out.append(
        "DEF MATCH_BASE EQU $%02X\nDEF MATCH_STRIDE EQU %d\n" % (up.base if up.base is not None else 0xFF, 3 + bw)
    )

    # the base's queue entries, by their first row's address and width (Rewrite)
    out.append(
        "DEF MATCH_BASE_HI EQU $%02X\nDEF MATCH_BASE_LO EQU $%02X\nDEF MATCH_BASE_W EQU %d\n"
        % (bdest >> 8, bdest & 0xFF, bw)
    )
    out.append("DEF MATCH_COUNT EQU %d\n" % len(up.blocks))
    out.append(
        "DEF MATCH_POSE EQU $%04X\nDEF MATCH_PLACE EQU $%04X\n"
        "DEF MATCH_STEP EQU $%04X\nDEF MATCH_STEP_UNSURE EQU $%02X\n"
        % (ov.drawn.pose, ov.drawn.place, ov.drawn.step, ov.drawn.unsure)
    )
    out.append("MatchSteps:\n" + db(ov.drawn.table(rom)))
    if list(up.blocks) != list(range(up.blocks[0], up.blocks[0] + len(up.blocks))):
        raise SystemExit("overlay: the first channel's blocks must be consecutive")
    order = sorted(groups)
    if any(d >= 0x9A00 for d in order):
        raise SystemExit("overlay: a block starts past row 15 (EngineScan reads pages $98-$99)")

    # per map page $98 and $99, by the address's low byte: the group of blocks that starts there + 1,
    # with bit 6 if all its blocks are the first channel's, bit 7 if all are the second's
    if len(order) >= 0x40:
        raise SystemExit("overlay: more than 63 block groups")
    for page in (0x98, 0x99):
        lows = [0] * 256
        for d in order:
            if d >> 8 == page:
                kinds = {e in up.blocks for w, h, e, numbers, offset in groups[d]}
                lows[d & 0xFF] = order.index(d) + 1 | (0x40 if kinds == {True} else 0x80 if kinds == {False} else 0)
        out.append("    ds ALIGN[8]\nMatchLo%02X:\n" % page + db(bytes(lows)))

    out.append("MatchGroups:\n" + "".join("    dw Match_%04X\n" % d for d in order))
    # the first channel's blocks drawn inside the base, for Rewrite: {db w, h, offset; tiles}
    inner = {e: (w, h, offset, numbers) for g in groups.values() for w, h, e, numbers, offset in g if offset != 0xFF}
    out.append("MatchByBlock:\n" + "".join(
        "    dw %s\n" % ("Inside_%02X" % e if e in inner else "0") for e in up.blocks))
    for e, (w, h, offset, numbers) in sorted(inner.items()):
        out.append("Inside_%02X:\n    db %d, %d, %d\n%s" % (e, w, h, offset, db(bytes(numbers))))

    # per first-row address, per width: the queue bytes (tiles) whose sum tells its blocks apart,
    # then per block that sum, the offset of its last row's count (0: one row) and the block
    for d in order:
        widths = sorted({c[0] for c in groups[d]}, reverse=True)
        out.append("Match_%04X:\n    db %d\n" % (d, len(widths)))
        for w in widths:
            same, seen = [], set()
            # the base first among look-alikes: Rewrite finds the base by its number
            for c in sorted((c for c in groups[d] if c[0] == w), key=lambda c: (-c[1], c[2] != up.base)):
                key = (c[1], tuple(c[3]))
                if key not in seen:  # a block with another's very tiles is drawn the same
                    seen.add(key)
                    same.append(c)

            cells = sum_cells(same, w) if len(same) > 1 else []  # one block needs no byte
            if cells is None:
                raise SystemExit("overlay: no sum of up to 4 tiles tells the blocks at $%04X, width %d apart" % (d, w))
            key = lambda c: sum(c[3][r * w + col] for r, col in cells) & 0xFF
            rows = [(key(c), (c[1] - 1) * (3 + w) + 2 if c[1] > 1 else 0, c[2]) for c in same]
            if any(last > 255 for _, last, _ in rows):
                raise SystemExit("overlay: a block at $%04X is too tall for its last row's offset" % d)
            offsets = [r * (3 + w) + 3 + col for r, col in cells]
            out.append(
                "    db %d, %d, %d, %s\n"
                % (w, 2 + len(offsets) + 3 * len(rows), len(offsets), ", ".join(map(str, offsets)))
            )
            out.append("    db %d\n" % len(rows))
            out.append("".join("    db $%02X, $%02X, %d\n" % row for row in rows))

    return "".join(out)


def give_slots(ov, screen, used):
    """a channel's palette that no metasprite entry uses has no OBJ slot yet: one that none of them uses"""
    for ch in ov.channels:
        want = {rgb15(c) for c in ov.colors[ch.name].values()}
        if any(want <= set(colors[1:]) for colors in screen.obj_colors):
            continue
        declared = [colors for _, colors in screen.objpals if want <= set(colors)]
        free = [n for n in range(8) if n not in used]
        if declared and free:
            screen.obj_colors[free[-1]] = [0] + list(declared[0])


def build_files(rom, screens, used_slots, out):
    """Compiles the overlay design and writes overlay_gen.inc and overlay_data.inc to `out`. used_slots: {state: the
    OBJ slots its metasprite entries use}.
    -> ({state: what the checkers need}, report lines)"""
    designs = load()
    if not designs:
        # the hooks stay, and find nothing to do (a state number never reached, a table never drawn)
        gen = ["DEF %s EQU %d\n" % (k, v) for k, v in NONE.items()]
        open(os.path.join(out, "overlay_match.inc"), "w").write(match_inc(None, None, 0xFF, None, None))
        open(os.path.join(out, "overlay_gen.inc"), "w").write("".join(gen))
        open(os.path.join(out, "overlay_data.inc"), "w").write(
            "OverlayBlocks:\n"
        )
        return {}, ["no sprite overlay"]

    if len(designs) != 1:
        raise SystemExit("overlay: the engine has room for one overlay design, found %d" % len(designs))
    ov = designs[0]
    if len(ov.channels) != 2 or ov.channels[1].base is not None:
        raise SystemExit("overlay: the engine wants two channels, the second without a base")
    up, st = ov.channels
    if st.blocks[0] <= up.blocks[-1]:
        raise SystemExit("overlay: the second channel's blocks must come after the first one's")
    state = romdata.NAMES.index(ov.state)
    s = screens[state]
    give_slots(ov, s, used_slots.get(state, set()))
    c = compile_overlay(ov, rom, s, state)
    numbers = allocate(c, set(s.obj_bank1))
    pal = {ch.name: overlay_slot(ov, s, ch) for ch in ov.channels}
    under = {
        (x // 8, y // 8) for px in c.pixels.values() for x, y in px
    }
    if any(s.attr[y][x] & 0x80 for x, y in under):
        raise SystemExit("overlay: a cell under the overlay has background priority (bit 7)")

    s.overlay_tiles = dict(zip(numbers, c.tiles))
    attr = lambda ch, flips: pal[ch.name] | VRAM_BANK1 | flips

    first = up.blocks[0]
    blocks = {e: (ch, rows) for ch in ov.channels for e, rows in c.entries[ch.name].items() if rows}
    gen = [
        "DEF OVL_STATE EQU %d\n" % state,
        "DEF OVL_POSE EQU $%04X\nDEF OVL_STEP EQU $%04X\n" % (ov.drawn.pose, ov.drawn.step),
        "DEF OVL_FIRST EQU $%02X\n" % first,
        "DEF OVL_COUNT EQU %d\n" % (st.blocks[-1] + 1 - first),
    ]
    data = ["OverlayBlocks:\n"]
    data += ["    dw %s\n" % ("Overlay_%02X" % e if e in blocks else "0") for e in range(first, st.blocks[-1] + 1)]
    for e, (ch, rows) in blocks.items():
        data.append("Overlay_%02X:\n    db %d\n" % (e, len(rows)))
        data += ["    db %d, %d, $%02X, $%02X\n" % (y, x, numbers[n], attr(ch, f)) for y, x, n, f in rows]

    open(os.path.join(out, "overlay_gen.inc"), "w").write("".join(gen))
    open(os.path.join(out, "overlay_data.inc"), "w").write("".join(data))
    open(os.path.join(out, "overlay_match.inc"), "w").write(match_inc(rom, ov, state, up, st))

    hexed = lambda t: tile_bytes(t).hex()
    info = {
        "tiles": {"%02X" % t: hexed(px) for t, px in s.overlay_tiles.items()},
        "channels": {
            ch.name: {
                "%02X" % e: {
                    "cells": {"%d,%d" % q: t for q, t in c.composites[(ch.name, e)].items()},
                    # y, x, tile bytes, attributes (flips and palette; the tile number varies)
                    "sprites": [
                        [
                            y,
                            x,
                            hexed(
                                c.tiles[n]
                            ),
                            attr(ch, f),
                        ]
                        for y, x, n, f in c.entries[ch.name][e]
                    ],
                }
                for e in ch.blocks
            }
            for ch in ov.channels
        },
    }
    counts = [len(v) for v in c.entries[up.name].values() if v]
    report = [
        "overlay %s: %s %d blocks with sprites (%d-%d each), %s %d; %d tiles, OBJ palettes %d and %d"
        % (ov.state, up.name, len(counts), min(counts), max(counts), st.name,
           sum(1 for v in c.entries[st.name].values() if v), len(numbers), pal[up.name], pal[st.name])
    ]
    return {state: info}, report
