"""Loads the screen designs in gwg/design/, falls back to the Super Game Boy baseline, and compiles
every state against the ROM and the survey snapshots."""

import glob, importlib.util, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.join(HERE, "..", "tools", "dx"), os.path.join(HERE, "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)
import attrs, baseline, design, floats, pal, render, romdata, sgbdata, sprites

SNAPSHOTS = os.path.join(HERE, "..", "project-data", "gwg1", "snapshots")
PAUSE_PALETTE = 7  # what a hand-written game design shows the pause bar (map rows 18-31) in
PAUSE_COLORS = dict(E="#ffffff", L="#a8a8a8", D="#585858", K="#000000")


class Cached:
    """the decoded pixels of a tile, kept: the design model asks for every cell of every frame again
    and again"""

    def tile(self, n, obj=False):
        cache = self.__dict__.setdefault("cache", {})
        if (n, obj) not in cache:
            cache[(n, obj)] = super().tile(n, obj)
        return cache[(n, obj)]


class Snapshot(Cached, render.Dump):
    pass


class Pristine(Cached, render.Dump):
    """what the game's generic loader leaves in VRAM for a state"""

    def __init__(self, rom, state):
        self.vram = rom.vram_after_load(state)
        self.oam = bytes(0xA0)
        self.io = bytearray(0x80)
        self.io[0x40] = romdata.SHADOW_LCDC.get(state, 0x83)
        self.io[0x43] = romdata.REST_SCX.get(state, 0)
        if state in romdata.WINDOW_COPY:
            self.io[0x4A], self.io[0x4B] = 136, 7


def frames_for(rom, state):
    """the pristine state, then every snapshot the survey filed under it"""
    first = Pristine(rom, state)
    out = [first]
    for path in sorted(glob.glob(os.path.join(SNAPSHOTS, "%02d_*.bin" % state))):
        d = Snapshot(path)
        if d.io[0x40] & 0x18 != first.io[0x40] & 0x18:
            raise SystemExit(
                "%s uses another tile addressing or map than the pristine state" % path
            )
        out.append(d)
    return out


def behind_pixels(state, cols):
    """per cell, the pixels that sprites with attribute bit 7 (or that could get it) ever covered,
    from the survey; a state the survey never saw may have them anywhere"""
    info = json.load(open(os.path.join(SNAPSHOTS, "info.json"))).get(str(state))
    if info is None:
        return {(x, y): [[True] * 8] * 8 for x in range(cols) for y in range(18)}
    return {
        tuple(int(v) for v in cell.split(",")): [
            [int(bits, 16) >> (63 - (r * 8 + c)) & 1 == 1 for c in range(8)] for r in range(8)
        ]
        for cell, bits in info["behind_pixels"].items()
    }


def shown_tile(name, cell):
    """the tile a screen shows at a map cell (the same in every recorded frame)"""
    frames = frames_for(baseline.current.rom, romdata.NAMES.index(name))
    shown = {f.bgmap()[cell[1]][cell[0]] for f in frames}
    if len(shown) != 1:
        raise design.DesignError("%s: cell %d,%d shows tiles %s" % ((name,) + cell + (sorted(shown),)))
    return shown.pop()


def cloud_rows(sem, cx, cy):
    """{line: (left, right)} of the cloud whose dithered outline fills cells (cx, cy) and the next; where the
    dither leaves out one end, the lines beside it give that end"""
    ends = {}
    for y in range(cy * 8, cy * 8 + 8):
        dots = [x for x in range(cx * 8, cx * 8 + 16) if sem[y][x] == "L"]
        if dots:
            ends[y] = (min(dots), max(dots))
    out = dict(ends)
    for y, (left, right) in ends.items():
        beside = [ends[n] for n in (y - 1, y + 1) if n in ends]
        if left == right and beside:
            near_left = left < cx * 8 + 8
            out[y] = (left, max(r for _, r in beside)) if near_left else (min(l for l, _ in beside), right)
    return out


def load_designs():
    screens = {}
    for path in sorted(glob.glob(os.path.join(HERE, "design", "*.py"))):
        spec = importlib.util.spec_from_file_location("design_" + os.path.basename(path)[:-3], path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for s in mod.SCREENS:
            screens[s.name] = s
    return screens


def compile_all(rom, only=None):
    """-> {state: compiled Screen} for every state, or just those in `only`. A state without a
    design in gwg/design/ gets the Super Game Boy baseline."""
    baseline.configure(rom, lambda state: frames_for(rom, state)[1:])
    designed = load_designs()
    out = {}

    for state in range(romdata.STATES):
        if only is not None and state not in only:
            continue
        name = romdata.NAMES[state]
        s = designed.get(name) or baseline.baseline(name)
        s.wide = state in romdata.WIDE_STATES
        pause_rows = [[PAUSE_PALETTE] * 32] * len(baseline.PAUSE_ROWS)

        # a design's pause_borrow: the bar shows in that palette's slot, in its own colors while out
        borrow = getattr(s, "pause_borrow", None)
        if state in romdata.GAME_STATES and borrow is None:
            if (
                len(s.bgpals) > PAUSE_PALETTE
                and s.bgpals[PAUSE_PALETTE] is not None
                and s.bgpals[PAUSE_PALETTE].name != "pause"
            ):
                raise SystemExit(
                    "%s: BG palette %d is reserved for the pause bar, found %s"
                    % (name, PAUSE_PALETTE, s.bgpals[PAUSE_PALETTE].name)
                )
            if len(s.bgpals) <= PAUSE_PALETTE or s.bgpals[PAUSE_PALETTE] is None:
                s.bg("pause", slot=PAUSE_PALETTE, **PAUSE_COLORS)
            pause_rows = getattr(s, "pause_rows", pause_rows)

        s.frames = frames_for(rom, state)
        if s.behind_pixels is None:
            s.behind_pixels = behind_pixels(state, 32 if s.wide else 20)

        out[state] = s.compile(s.frames)
        colors = dict(s.objpals)

        # an entry painted with a floating palette takes its fallback's slot (floats.py)
        fallback = floats.names(s)
        out[state].entry_colors = {
            k: tuple(colors[fallback.get(n, n)]) for k, n in s.entry_palette.items()
        }
        out[state].entry_float = {k: n for k, n in s.entry_palette.items() if n in fallback}
        for x, y in out[state].patches:
            shown = {f.bgmap()[y][x] for f in s.frames}
            if len(shown) > 1:
                raise design.DesignError(
                    "%s: the game redraws map cell %d,%d (it shows tiles %s in the survey), "
                    "a stamp would be overwritten or left on the wrong tile"
                    % (name, x, y, " ".join("%02X" % t for t in sorted(shown)))
                )

        if state in romdata.GAME_STATES:
            if borrow is not None:
                slot = out[state].palette_index(borrow)
                pause_rows = [[slot] * 32] * len(baseline.PAUSE_ROWS)
                colors = [pal.rgb555(PAUSE_COLORS[k]) for k in "ELDK"]
                attrs.set_pause_raster(out[state], slot, colors)
            for y, row in zip(baseline.PAUSE_ROWS, pause_rows):
                out[state].attr[y] = list(row)

    return out


def render_design(s, state, frame):
    """-> 160 x 144 list of 15-bit colors: what a compiled design makes of a dump (sprites in the
    order a plain Game Boy draws them, each in the colors and pixels its metasprite entry has, or
    by its tile's palette where no entry is found; the window in the attributes of the map cells
    Game Select copies it from)"""
    out = []
    for row in sgbdata.bg_pixels(frame):
        line = []
        for i, kind, cx, cy, t, r, c in row:
            if kind:
                cell = romdata.WINDOW_COPY[state][0] - 0x9800 + cx
                cx, cy = cell % 32, cell // 32
            a = s.attr[cy][cx]
            if not kind and (cx, cy) in s.patches:
                i = s.bank1[s.patches[(cx, cy)]][r][c]
            elif a & 8:
                i = s.bank1.get(t, frame.tile(t))[r][c]
            line.append(s.bg_colors[a & 7][i])
        out.append(line)

    rom = baseline.current.rom
    drawn = sprites.oam_entries(rom, state, frame)
    tiles = {n: s.entry_pixels[key] for n, key in drawn.items() if key in s.entry_pixels}
    idx = sgbdata.bg_indices(frame)
    for x, y, i, obp, behind, tile, n in sgbdata.drawn_sprites(frame, tiles, cgb=True):
        if behind and idx[y][x]:
            continue
        if n in drawn:
            out[y][x] = sprites.wanted(s, drawn[n], tile, obp)[i - 1]
        else:
            e = s.sprite_table[tile]
            out[y][x] = s.obj_colors[(e >> 4 if obp else e) & 7][i]

    return out
