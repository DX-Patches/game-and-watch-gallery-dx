"""Designs generated from the game's own Super Game Boy coloring.

A Super Game Boy palette keeps the tile's color indexes, so a design made from its data needs no
re-indexed tiles: BG palettes 0-3 are the state's four palettes, and each map cell gets the palette
the attribute file gives the screen cell where the map cell is shown.

A hand-written design starts from it and overrides what it wants (later paint rules win):

    import baseline
    s = baseline.baseline("title")
    s.bg("glow", slot=4, E="#ffffff", L="#ffd020", D="#f04018", K="#000000")
    s.paint("glow", rect=(2, 4, 17, 5))
    s.sprite("obj2", [0x40, 0x41])              # sprite tiles to another OBJ palette: obj0,
                                                # obj1, ... as numbered here
    SCREENS = [s]
"""

import collections, functools, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.join(HERE, "..", "tools", "dx"), os.path.join(HERE, "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)
import design, romdata, sgbdata

# map rows the pause bar shows (through SCY = 144) at the top of the screen
PAUSE_ROWS = range(18, 32)
# Super Game Boy mode selects: never surveyed, sprites as the Game Boy twin
MIRROR = {17: 16, 19: 18, 21: 20, 23: 22}


class FixedPalette:
    """a BG palette whose pixels keep the indexes of the original art (duck-types
    design.BGPalette)"""

    where = dict(E=0, F=0, G=0, H=0, W=0, L=1, D=2, K=3)

    def __init__(self, name, colors):
        self.name = name
        self.colors = list(colors)


class Baselines:
    def __init__(self, rom, snapshots):
        """snapshots(state) -> the survey's dumps of the state"""
        self.rom, self.sgb, self.snapshots = rom, sgbdata.Sgb(rom), snapshots
        self.choice = {}
        for state in range(romdata.STATES):
            strong, weak = self.vote(state)
            self.choice[state] = self.choose(strong, weak)
        for state, twin in MIRROR.items():
            self.choice[state] = dict(self.choice[twin])

    def vote(self, state):
        """-> (strong, weak), each {(tile, obp): [sprite pixels over palette k]}: the survey's
        sprites by the screen cell they are in. A pixel the palette register turns into shade 0
        shows the shared color 0 whatever the palette, so it is only a weak vote."""
        attrs = self.sgb.attributes(state)
        regs = self.sgb.registers(state)
        shade = (sgbdata.shades(regs[1]), sgbdata.shades(regs[2]))
        strong = collections.defaultdict(lambda: [0] * 4)
        weak = collections.defaultdict(lambda: [0] * 4)
        for frame in self.snapshots(state):
            for x, y, i, obp, behind, tile in sgbdata.sprite_pixels(frame):
                (strong if shade[obp][i] else weak)[(tile, obp)][attrs[y >> 3][x >> 3]] += 1
        return strong, weak

    @staticmethod
    def choose(strong, weak):
        """-> {(tile, obp): palette k} for every tile. A tile never seen takes the palette of the
        nearest seen tile number (same sprite sheet), or the state's most common one"""
        best = lambda v: max(range(4), key=lambda k: (v[k], -k))
        picked = {key: best(v) for key, v in weak.items()}
        picked.update({key: best(v) for key, v in strong.items()})
        total = [sum(v[k] for v in strong.values()) for k in range(4)]

        out = {}
        for obp in (0, 1):
            seen = sorted(t for t, o in picked if o == obp)
            for t in range(256):
                near = min(seen, key=lambda s: (abs(s - t), s)) if seen else None
                out[(t, obp)] = (
                    picked[(t, obp)]
                    if (t, obp) in picked
                    else picked[(near, obp)]
                    if seen
                    else best(total)
                )

        return out

    @functools.lru_cache(maxsize=None)
    def colors(self, state, obp, k):
        """the three OBJ colors of sprites that a Super Game Boy draws with palette k, through the
        state's OBPx"""
        pal = self.sgb.palettes(state)[k]
        reg = sgbdata.shades(self.sgb.registers(state)[1 + obp])
        return tuple(pal[reg[i]] for i in (1, 2, 3))


current = None


def configure(rom, snapshots):
    """read the ROM and the survey once; designs built afterwards start from them"""
    global current
    if current is None or current.rom.data != rom.data:
        current = Baselines(rom, snapshots)


def screen_column(state, x):
    """screen column a map column is shown in (Game Select scrolls: its rest position is the one
    drawn)"""
    return min(max(x - romdata.REST_SCX.get(state, 0) // 8, 0), 19)


def baseline(name):
    """a new design.Screen holding the Super Game Boy coloring of the screen called `name`"""
    state = romdata.NAMES.index(name)
    b = current
    pals, attrs = b.sgb.palettes(state), b.sgb.attributes(state)
    s = design.Screen(name)
    s.entry_palette = {}  # (bank, metasprite entry address) -> OBJ palette name, see poses.paint

    # (bank, metasprite entry address) -> 8x8 new indexes the entry shows from VRAM bank 1
    s.entry_pixels = {}
    s.wide = state in romdata.WIDE_STATES
    s.bgpals = [FixedPalette("sgb%d" % k, pals[k]) for k in range(4)]

    cells = collections.defaultdict(list)
    for y in range(18):
        for x in range(32 if s.wide else 20):
            cells[attrs[y][screen_column(state, x)]].append((x, y))
    for k in range(4):
        if cells[k]:
            s.paint("sgb%d" % k, cells=cells[k])

    if state in romdata.GAME_STATES:
        s.pause_rows = [
            [attrs[y][screen_column(state, x)] for x in range(32)] for y in range(len(PAUSE_ROWS))
        ]
        s.bgpals += [None] * 3 + [FixedPalette("pause", pals[0])]

    palettes = {}  # OBJ palettes by colors, numbered in order of first use
    for obp in (0, 1):
        for t in range(256):
            colors = b.colors(state, obp, b.choice[state][(t, obp)])
            if colors not in palettes:
                palettes[colors] = len(palettes)
                s.objpals.append(("obj%d" % palettes[colors], list(colors)))

    for obp in (0, 1):
        for colors, n in palettes.items():
            tiles = [
                t for t in range(256) if b.colors(state, obp, b.choice[state][(t, obp)]) == colors
            ]
            if tiles:
                s.sprite("obj%d" % n, tiles, obp)

    return s
