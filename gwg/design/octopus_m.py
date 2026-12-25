"""Octopus, Modern mode: blue sky, a blue sea with white crests, a pink octopus with white spots,
a gold chest. The arms move through every sea cell, so those cells show one bank-1 copy per tile."""

import copy

import attrs, baseline, companions, design, designs, pal, poses, redraw, romdata, vivid
from vivid import GOLD, INK, MARIO_RED, MARIO_SKIN, SKY, WHITE

SEA = "#0058e0"
PINK = "#ff5aa4"
GREEN = "#5ae639"
BROWN = "#c46a20"
TREASURE = "#ffe05a"
DROP = "#9cd0ff"
STRIPE = MARIO_RED

STATE = romdata.NAMES.index("octopus_m")


def fixed(name, *hexes):
    """a palette that keeps the art's color indexes in bank 0"""
    return baseline.FixedPalette(name, [pal.rgb555(h) for h in hexes])


octopus = baseline.baseline("octopus_m")
# 09:5555 draws arm tips and the caught diver (poses 7:18, 19, 128-138, dy -8..8) behind the
# background only for an anchor Y of 64-95: screen rows 56-110
BEHIND_ROWS = range(7, 14)
octopus.bgpals, octopus.rules = [], []
octopus.objpals, octopus.sprite_rules = [], []

# G is never seeded: it only holds the boat's stripe color in the palette's free slot
octopus.bg("sky", E=SKY, G=STRIPE, W=WHITE, L=SKY, D=WHITE, K=INK)
# digits (rewritten at run time) and MISS keep the art's indexes
octopus.bgpals.append(fixed("hud", SKY, SKY, INK, INK))
octopus.bgpals.append(fixed("sea", SEA, PINK, WHITE, INK))
octopus.bgpals.append(fixed("weed", SEA, GREEN, BROWN, INK))
octopus.bg("chest", first="F", F=SEA, W=WHITE, L=GOLD, D=GOLD, K=INK)
# the diver's miss mark, in the colors of his cap (the engine gives the cells this palette as the
# game draws a mark: attrs.py); until then they keep the sky's, for the cloud's white
octopus.bgpals.append(fixed("mark", SKY, MARIO_SKIN, MARIO_RED, INK))
octopus.bgpals.append(fixed("tipweed", SEA, PINK, GREEN, INK))
# the rock beside the octopus, where empty is a back arm's white dots, and the Game A / B sign's cell
octopus.bgpals.append(fixed("rock", WHITE, PINK, GREEN, INK))
# the pause bar shows in the tipweed slot, which only row 13 uses (attrs.py), so the rock has its own
octopus.pause_borrow = "tipweed"

# tile 74: a loose stone beside a back arm's dotted edge
ROCK_CELLS = [(18, 8), (17, 10)]
octopus.paint("sea", rect=(0, 0, 19, 17))
octopus.paint("sky", rect=(0, 0, 19, 2))
octopus.paint("hud", rect=(8, 0, 11, 1))
octopus.paint("hud", cells="12,0 13,0")
octopus.paint("mark", rect=(14, 0, 19, 1))
octopus.paint("weed", cells="0,11 1,11 2,11 0,12 1,12 2,12 3,12")
octopus.paint("weed", rect=(0, 14, 14, 17))
octopus.paint("weed", rect=(0, 13, 10, 13))
octopus.paint("chest", rect=(15, 13, 19, 17))
# the weed at the chest's left (tile CB, and the top of DF); an arm that reaches here ends in tile 29
octopus.paint("tipweed", cells="15,13")
octopus.paint("weed", cells="15,14")
# loose stones in the rock beside the octopus: these cells never show its tiles
octopus.paint("weed", cells="16,10 16,11 17,12")
octopus.paint("rock", cells=" ".join("%d,%d" % c for c in ROCK_CELLS))
# the Game A / B sign in the corner (tile EF, written when a game starts, so it stays in bank 0)
octopus.paint("rock", cells="0,17")

# the wave line keeps bank 0: its tiles (BB, BC) are animated, and use only sea (0) and white (2)
WAVES = [(x, 3) for x in range(14)]


# the survey saw only the ones digit, so the design also compiles against frames with the whole HUD
MARK_CELLS = (14, 16, 18)
MISS_TILES = {(12, 0): 0xD6, (13, 0): 0xD7}
MARK_TILES = {(0, 0): 0x5A, (1, 0): 0x5B, (0, 1): 0x5C, (1, 1): 0x5D}
DIGIT_CELLS = [(x, y) for x in (8, 9, 10, 11) for y in (0, 1)]


def with_hud(frame, digits=(0xE0, 0xE1)):
    out = copy.copy(frame)
    out.__dict__.pop("cache", None)
    vram = bytearray(frame.vram)
    base = 0x1C00 if frame.io[0x40] & 8 else 0x1800
    shown = dict(MISS_TILES)
    for x in MARK_CELLS:
        shown.update({(x + dx, dy): t for (dx, dy), t in MARK_TILES.items()})
    for (x, y), t in shown.items():
        vram[base + y * 32 + x] = t
    for x in (8, 9, 10, 11):
        vram[base + x] = digits[0]
        vram[base + 32 + x] = digits[1]
    out.vram = bytes(vram)
    return out


def pockets(frame, box):
    """the paper pockets (4-connected pixels of color index 0) inside box (x0, y0, x1, y1)"""
    x0, y0, x1, y1 = box
    m = frame.bgmap()
    idx = {
        (x, y): frame.tile(m[y // 8][x // 8])[y % 8][x % 8]
        for x in range(x0, x1)
        for y in range(y0, y1)
    }
    seen, blobs = set(), []
    for start in idx:
        if idx[start] or start in seen:
            continue
        todo, comp = [start], []
        seen.add(start)
        while todo:
            a, b = todo.pop()
            comp.append((a, b))
            for n in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                if n in idx and not idx[n] and n not in seen:
                    seen.add(n)
                    todo.append(n)
        blobs.append(comp)

    return blobs


def sky_art(frame):
    """clouds, boat and foam: pockets that are not dither holes or slivers between crests"""
    return [
        p
        for comp in pockets(frame, (0, 0, 160, 25))
        if len(comp) > 1 and min(q[1] for q in comp) < 23
        for p in comp
    ]


octopus.paper(rect=(0, 0, 19, 2), region="E")
octopus.mark("W", sky_art(designs.frames_for(baseline.current.rom, STATE)[0]))
# tile 5F is in both clouds; at the left one this pixel has no paper beside it
octopus.mark("W", [(15, 16)])
# open water, so the paper in the chest cells is sea
octopus.mark("F", [(40, 60)])

# the arm records at 09:76CB (00 20-2B 2F 37-3F 99-9F) and every tile recorded play shows in the sea
OCTOPUS_TILES = (
    [0x00, 0x01, 0x02, 0x03, 0x04, 0x07, 0x08, 0x1C, 0x1F, *range(0x20, 0x2C), 0x2C, 0x2D, 0x2E, 0x2F]
    + [*range(0x37, 0x40), 0x51, 0x6B, *range(0x6C, 0x74), *range(0x75, 0x80), *range(0x99, 0xA0), *range(0xA4, 0xB0)]
    + [0xB6, 0xB7, 0xB8, 0xB9, 0xC1, 0xC2, 0xCC, 0xD4, 0xD8, 0xDD, *range(0xF0, 0x100)]
)
# color-0 pixels that are the octopus' spots, shine, eye or suckers (bit 63 = row 0, column 0)
SPOTS = {
    0x03: 0x464E440C00000000, 0x07: 0x2111000200000000, 0x1F: 0x0000000000000402, 0x20: 0x0000000030300000,
    0x22: 0x0000000000303000, 0x23: 0x0000303000000604, 0x25: 0x00000C0C00002000,
    0x27: 0x000000000C0C0000, 0x28: 0x0000000006060000, 0x2A: 0x000000000C0C0000,
    0x2B: 0x0000404020200000, 0x2D: 0x0006060000000000, 0x2E: 0x0000000004041010,
    0x37: 0x00300C0000000000, 0x39: 0x0000040402020000, 0x3B: 0x0000020030300000,
    0x3C: 0x0000000000202000, 0x3D: 0x00000C0C00000000, 0x3E: 0x0000202040400000,
    0x3F: 0x0000020204040000, 0x6C: 0x0000000000303000, 0x6E: 0x0030300000000000,
    0x70: 0x0040200000000000, 0x72: 0x0000000000000200, 0x73: 0x000000000000000C,
    0x75: 0x0000000080804000, 0x77: 0x0000000000303000,
    0x78: 0x8080000000800000, 0x79: 0x0000001C03000000, 0x7A: 0x0000000468000000,
    0x99: 0x000C300000000000, 0x9A: 0x30300000000C3000, 0x9C: 0x0000600000000000,
    0x9E: 0x0000060000000000, 0x9F: 0x0C0C000000300C00, 0xA5: 0x00060600000000C0,
    0xA7: 0xC000000000000000, 0xA8: 0x0000000018180000, 0xA9: 0x0000000000000030,
    0xAA: 0x0000000018180000, 0xAB: 0x0000003030000000, 0xB7: 0x000000000000000C,
    0xB8: 0x0C0C000000000000, 0xC1: 0x6060000000000000, 0xC2: 0x0040000000000000,
    0xD4: 0x0000000018180000, 0xF1: 0x00000000010F3080, 0xF2: 0x0000001FFF800000,
    0xF3: 0x00000080E0060600, 0xF5: 0x0000001020000000, 0xF6: 0x0000001038100000,
    0xF7: 0x00000C1E1E0C0000, 0xFA: 0x3030000000000000, 0xFB: 0x0000081818100000,
    0xFD: 0x00000000001C3060, 0xFE: 0x0C00000000000000,
}
# sea palette indexes: 0 sea, 1 pink (the art's light and dark gray), 2 white, 3 black
SEA_INDEX = {1: 1, 2: 3, 3: 3}  # white spots, the shading black


def spotted(t, px):
    mask = SPOTS.get(t, 0)
    return [
        [
            (2 if mask >> (63 - (r * 8 + c)) & 1 else 0) if px[r][c] == 0 else SEA_INDEX[px[r][c]]
            for c in range(8)
        ]
        for r in range(8)
    ]


# 0A:6302 copies GAME OVER from 04:7467 into tiles 30-36, which only row 9 shows on the playfield,
# so bank 1 can hold the letters themselves
LETTERS = range(0x30, 0x37)
LETTER_INDEX = {0: 0, 1: 2, 2: 3, 3: 3}


def letter(rom, t):
    b = [rom.u8(4, 0x7467 + (t - 0x30) * 16 + i) for i in range(16)]
    index = lambda r, c: (b[r * 2] >> (7 - c) & 1) | (b[r * 2 + 1] >> (7 - c) & 1) << 1
    return [[LETTER_INDEX[index(r, c)] for c in range(8)] for r in range(8)]


def mark_tiles(s, frame):
    """the miss mark: sky outside its ring, a skin face, a red helmet; tile 50 flat sky, and the
    cloud's right end (52, 53), which those cells show until the first miss, keeps its white"""
    tiles = [[frame.tile(MARK_TILES[(dx, dy)]) for dx in (0, 1)] for dy in (0, 1)]
    px = lambda x, y: tiles[y // 8][x // 8][y % 8][x % 8]
    outside, todo = set(), [(x, y) for x in range(16) for y in (0, 15)] + [
        (x, y) for x in (0, 15) for y in range(16)
    ]
    while todo:
        x, y = todo.pop()
        if (x, y) in outside or not (0 <= x < 16 and 0 <= y < 16) or px(x, y) == 3:
            continue
        outside.add((x, y))
        todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]

    out = {0x50: [[0] * 8 for _ in range(8)]}
    for (dx, dy), t in MARK_TILES.items():
        out[t] = [
            [
                0 if (dx * 8 + c, dy * 8 + r) in outside else {0: 1, 1: 2, 2: 3, 3: 3}[v]
                for c, v in enumerate(row)
            ]
            for r, row in enumerate(frame.tile(t))
        ]

    sem, m = s.classify(frame)
    for cx in (14, 15):
        t = m[1][cx]
        out[t] = [
            [
                2 if v == 0 and sem[8 + r][cx * 8 + c] == "W" else {0: 0, 1: 0, 2: 3, 3: 3}[v]
                for c, v in enumerate(row)
            ]
            for r, row in enumerate(frame.tile(t))
        ]

    return out


BOAT = [(x, 1) for x in range(3, 7)] + [(x, 2) for x in range(2, 9)]


def boat_stripe(frame, s):
    """light gray pixels beside another one in their row (the sky's dither has none) are the boat's
    stripe, but for the end of the cloud's base line behind its stern"""
    m = frame.bgmap()
    idx = lambda x, y: frame.tile(m[y // 8][x // 8])[y % 8][x % 8] if 0 <= x < 160 else 0
    stripe = s.bgpals[s.palette_index("sky")].where["G"]
    out = {}
    for cx, cy in BOAT:
        t = m[cy][cx]
        px = [row[:] for row in s.bank1.get(t, frame.tile(t))]
        for r in range(8):
            for c in range(8):
                x, y = cx * 8 + c, cy * 8 + r
                if x > 22 and idx(x, y) == 1 and 1 in (idx(x - 1, y), idx(x + 1, y)):
                    px[r][c] = stripe
        out[t] = px
    return out


# the game rewrites the digit tiles in bank 0 only
BANK0_ONLY = DIGIT_CELLS


def compile_octopus(frames):
    frames = frames + [with_hud(frames[0]), with_hud(frames[0], (0xE2, 0xE3))]
    s = design.Screen.compile(octopus, frames)
    rom = baseline.current.rom
    first = frames[0]
    copies = {}  # tile -> (pixels, what)

    def put(t, px, what):
        if t in copies and copies[t][0] != px:
            raise design.DesignError(
                "octopus_m: tile %02X needs one copy for %s and another for %s"
                % (t, copies[t][1], what)
            )
        copies[t] = (px, what)

    sea = s.palette_index("sea")
    sea_cells = [
        (x, y)
        for y in range(18)
        for x in range(20)
        if s.attr[y][x] & 7 == sea and (x, y) not in WAVES
    ]
    for frame in frames:
        m = frame.bgmap()
        stray = {m[y][x] for x, y in sea_cells} - set(OCTOPUS_TILES)
        if stray:
            raise design.DesignError(
                "octopus_m: the sea shows tiles %s that OCTOPUS_TILES does not name"
                % " ".join("%02X" % t for t in sorted(stray))
            )

    for t in OCTOPUS_TILES:
        put(t, spotted(t, first.tile(t)), "the sea")
    for t in LETTERS:
        put(t, letter(rom, t), "GAME OVER")
    for x, y in sea_cells:
        s.attr[y][x] = sea | 8
    for t, px in mark_tiles(s, first).items():
        put(t, px, "the miss marks")
    for x in range(14, 20):
        for y in (0, 1):
            s.attr[y][x] = s.palette_index("sky") | 8
    for t, px in boat_stripe(first, s).items():
        put(t, px, "the boat")
    for x, y in BOAT:
        s.attr[y][x] = s.palette_index("sky") | 8

    # the weed's light gray is green; the arm tip there keeps its sea copy
    green = lambda t: [[{0: 0, 1: 2, 2: 3, 3: 3}[v] for v in row] for row in first.tile(t)]
    put(0xCB, green(0xCB), "the weed by the chest")
    s.attr[13][15] = s.palette_index("tipweed") | 8
    put(0x74, green(0x74), "the rock")
    for x, y in ROCK_CELLS:
        s.attr[y][x] = s.palette_index("rock") | 8

    # any other bank-1 cell must still find the copy the model made for it (or the original)
    mine = {s.palette_index(n) for n in ("sea", "mark", "tipweed", "rock")}
    for frame in frames:
        m = frame.bgmap()
        for y in range(18):
            for x in range(20):
                t = m[y][x]
                if not s.attr[y][x] & 8 or s.attr[y][x] & 7 in mine or (x, y) in BOAT + MARK_AREA:
                    continue
                if t in copies and s.bank1.get(t, frame.tile(t)) != copies[t][0]:
                    raise design.DesignError(
                        "octopus_m: cell %d,%d shows tile %02X from bank 1, which %s needs "
                        "otherwise" % (x, y, t, copies[t][1])
                    )

    for t, (px, _) in copies.items():
        if px == first.tile(t) and t not in LETTERS:
            s.bank1.pop(t, None)
        else:
            s.bank1[t] = px

    wrong = [c for c in BANK0_ONLY if s.attr[c[1]][c[0]] & 8]
    if wrong:
        raise design.DesignError(
            "octopus_m: cells %s must stay in bank 0 (the game rewrites their tiles)"
            % " ".join("%d,%d" % c for c in wrong)
        )

    s.errors = {}
    s.check_hidden_sprites(frames)
    s.check_animated_tiles(frames)
    if s.errors:
        raise design.DesignError(
            "octopus_m: %d problems\n%s"
            % (len(s.errors), "\n".join("  " + m for m in sorted(s.errors)[:40]))
        )

    return s


MARK_AREA = [(x, y) for x in range(14, 20) for y in (0, 1)]
marks = attrs.Marks(octopus, group=7, cells=(14, 0, 19, 1))
marks.head("diver", (0x5A, 0x5B, 0x5C, 0x5D), palette="mark")
octopus.compile = marks.compile(compile_octopus)


def behind():
    """the survey's behind-background pixels in the rows the code allows, without the octopus' white pixels: an arm in
    front of a caught diver hides him there too"""
    rom = baseline.current.rom
    white = {}
    for f in designs.frames_for(rom, STATE):
        m = f.bgmap()
        for y in BEHIND_ROWS:
            for x in range(20):
                t = m[y][x]
                if t in SPOTS:
                    w = white.setdefault((x, y), [[False] * 8 for _ in range(8)])
                    for r in range(8):
                        for c in range(8):
                            w[r][c] |= bool(SPOTS[t] >> (63 - (r * 8 + c)) & 1)

    out = {}
    for cell, mask in designs.behind_pixels(STATE, 20).items():
        if cell[1] not in BEHIND_ROWS:
            continue
        w = white.get(cell)
        out[cell] = [[mask[r][c] and not (w and w[r][c]) for c in range(8)] for r in range(8)]

    return out


octopus.behind_pixels = behind()

# --- sprites (group 7) ---
# Per entry (poses.paint), not per tile: poses hold two figures and arm tiles go through both OBPs
octopus.obj("diver", " ".join((WHITE, MARIO_RED, INK)))
octopus.obj("helmet", " ".join((MARIO_SKIN, MARIO_RED, INK)))
octopus.obj("lakitu", " ".join((WHITE, vivid.YELLOW, INK)))
# Peach in the ending's colors: yellow hair and crown, her own skin, a deep pink dress
octopus.obj("peachhead", " ".join((vivid.YELLOW, vivid.SKIN, INK)))
# her dress shares its tiles with the bottom of her face
octopus.obj("dress", " ".join((vivid.PINK, vivid.SKIN, INK)))
# the arm tips are flat pink like the background arms (ARMS below); the white is the caught diver's suit
octopus.obj("arm", " ".join((WHITE, PINK, INK)))
octopus.obj("gold", " ".join((TREASURE, GOLD, INK)))
octopus.obj("water", " ".join((DROP, WHITE, INK)))

GROUP = 7
painter = poses.Painter(octopus, GROUP)
give, cast = painter.give, painter.cast


# crawling on hands and knees (161, 163) he looks to the side: his face is in the middle row
CRAWL_FACE = {0x74, 0x75}


def diver(frames, entries=None):
    """head row (the top 8 pixels of the figure) in the helmet palette, the rest in the suit's"""
    for f in frames:
        found = [e for e in poses.entries(GROUP, [f]) if entries is None or entries(e)]
        top = min(e.y for e in found)
        if f in (161, 163):
            give("helmet", [e for e in found if e.tile in CRAWL_FACE])
            found = [e for e in found if e.tile not in CRAWL_FACE]
        give("helmet", [e for e in found if e.y < top + 8])
        give("diver", [e for e in found if e.y >= top + 8])


def peach(frames, entries=None):
    """Peach: her head row (hair, crown, face) in one palette, her dress below"""
    for f in frames:
        found = [e for e in poses.entries(GROUP, [f]) if entries is None or entries(e)]
        top = min(e.y for e in found)
        give("peachhead", [e for e in found if e.y < top + 8])
        give("dress", [e for e in found if e.y >= top + 8])


def carrying(frames):
    """the diver with the treasure bag at his left, below the head"""
    for f in frames:
        found = poses.entries(GROUP, [f])
        give("gold", [e for e in found if e.x < 8 and e.y >= 8])
        diver([f], lambda e: not (e.x < 8 and e.y >= 8))


diver(poses.spans((0, 2), (7, 10), (85, 98), (139, 163)))
# caught, he lies on his back in the curl of an arm: his face and cap, the arm's tip round his waist, his body
CAUGHT_POSES = poses.spans((18, 19), (112, 115), (172, 175))
CAUGHT_FACE, CAUGHT_WAIST = {0x58, 0x5B, 0x5E, 0x61, 0x95}, {0x59, 0x5A, 0x5F, 0x60}
for f in CAUGHT_POSES:
    found = poses.entries(GROUP, [f])
    give("helmet", [e for e in found if e.tile in CAUGHT_FACE])
    give("arm", [e for e in found if e.tile in CAUGHT_WAIST])
    give("diver", [e for e in found if e.tile not in CAUGHT_FACE | CAUGHT_WAIST])
carrying(poses.spans((13, 15), (102, 111)))
# the boat: Mario (cap, no helmet) and Peach side by side, a heart beside her; the diver jumping in
HEART = 0x2F
for f in (16, 17):
    found = poses.entries(GROUP, [f])
    give("helmet", [e for e in found if e.x < 20])
    give("diver", [e for e in found if e.tile == HEART])
    peach([f], lambda e: e.x >= 20 and e.tile != HEART)
diver([74], lambda e: e.x < 20)
peach([74], lambda e: e.x >= 20)
peach(poses.spans((25, 28)))
# Lakitu, who crosses the sky at 500 points: goggles white, face and hands yellow, his cloud white with a light shade
for f in (44, 45):
    found = poses.entries(GROUP, [f])
    top = min(e.y for e in found)
    give("lakitu", [e for e in found if e.y < top + 8])
    give("water", [e for e in found if e.y >= top + 8])
# never drawn: a bag's knot beside pieces of Peach
for f in (83, 84):
    found = poses.entries(GROUP, [f])
    give("gold", [e for e in found if e.tile == 0x66])
    give("dress", [e for e in found if e.tile != 0x66])
# hearts: red with a white shine
cast("diver", poses.spans((41, 43), (46, 51)))
cast("arm", poses.spans((20, 21), (23, 24), (75, 82), (127, 138)))
# black ink puffs and streaks: indexes 3 only
cast("arm", poses.spans((31, 40), (54, 70)))
cast("water", poses.spans(6, 22, (71, 73)))
# the treasure bag on its own (tile 05), as he lifts it and swims back with it: the gold it has
# in the chest, not the water's blue and white
cast("gold", poses.spans((3, 5), 11, 12, (99, 101)))
# two sweat drops over a splash (tile 7C, the same burst as the star)
for f in poses.spans((116, 123)):
    found = poses.entries(GROUP, [f])
    give("gold", [e for e in found if e.tile == 0x7C])
    give("water", [e for e in found if e.tile != 0x7C])
cast("gold", poses.spans(29, 30, 52, 53, (124, 126)))
# the thrown treasure bag leaves a trail of water streaks (tile 90)
for f in poses.spans((164, 171)):
    found = poses.entries(GROUP, [f])
    give("water", [e for e in found if e.tile == 0x90])
    give("gold", [e for e in found if e.tile != 0x90])


# Mario on the boat draws his cap, face and shirt all in dark gray
MARIO_FIGURE = redraw.Figure(octopus, GROUP, [16, 17], keep=lambda e: e.x < 20 and e.tile != HEART)
for f in (16, 17):
    MARIO_FIGURE.region("cap", f, rect=(0, 0, 13, 4), of="gray white")
    MARIO_FIGURE.region("shirt", f, rect=(0, 10, 13, 15), of="gray")
MARIO_FIGURE.region("cap", 16, pixels="10,4 11,4")
MARIO_FIGURE.region("hand", 17, rect=(14, 5, 23, 10), of="gray white")
redraw.recolor(
    octopus,
    MARIO_FIGURE,
    dict(outline=INK, black=INK, cap=MARIO_RED, shirt=MARIO_RED, gray=MARIO_SKIN, white=MARIO_SKIN, hand=MARIO_SKIN),
    ["helmet"],
)

# The crawling diver's face is white like his suit. His suit's white in the face's two tiles, which have no room for it,
# goes to the sprites beside and below them, moved over it.
CRAWL = redraw.Figure(octopus, GROUP, [161, 163])
for f, left in ((161, 13), (163, 3)):
    pose = CRAWL.poses[f]
    face = lambda x, y, left=left: left <= x < left + 8 and 8 <= y < 14
    redraw.share_out(
        octopus, pose,
        lambda x, y: {1: MARIO_SKIN if face(x, y) else WHITE, 2: MARIO_RED, 3: INK}[pose.index[y][x]],
        {0x73: (2, 0), 0x77: (2, 0), 0x78: (1, -1), 0x79: (-2, 0)},
    )

# the arm tips' light gray is their body, as in the background arms
ARM_POSES = poses.spans((20, 21), (23, 24), (75, 82), (127, 138))
ARMS = redraw.Figure(octopus, GROUP, ARM_POSES, outline=False)
redraw.recolor(octopus, ARMS, dict(black=INK, gray=PINK, white=PINK), ["arm"])
WAIST = redraw.Figure(octopus, GROUP, CAUGHT_POSES, keep=lambda e: e.tile in CAUGHT_WAIST, outline=False)
for f in (18, 19):
    WAIST.region("boot", f, rect=(10, 0, 15, 7), of="gray")
# his raised boot's red edge, in one tile with the arm's pink, is clear there and a sprite of its own
redraw.recolor(octopus, WAIST, dict(black=INK, gray=PINK, white=WHITE, boot=None), ["arm"])
waist_classes = WAIST.tile_classes()
octopus.companion_entries = {(e.bank, e.addr) for pose in WAIST.poses.values() for e in pose.entries}
companions.paint(
    octopus, GROUP, {"waist": redraw.Figure(octopus, GROUP, [18, 19], keep=lambda e: e.tile in CAUGHT_WAIST)},
    lambda who, key, r, c: dict(black=INK, gray=PINK, white=WHITE, boot=MARIO_RED).get(waist_classes[key][r][c]),
    {"waist": ["arm"]}, ["diver"], unseen=poses.spans((172, 175)), behind=True,
)

# Lakitu's cloud reaches into the tiles of his head
LAKITU = redraw.Figure(octopus, GROUP, [44, 45], outline=False)
LAKITU.region("cloud", 45, rect=(3, 7, 11, 7), of="white gray")
for f in (44, 45):
    LAKITU.region("goggles", f, rect=(5, 3, 9, 4), of="white")
    LAKITU.region("cloud", f, rect=(0, 8, 14, 15), of="white")
    LAKITU.region("shade", f, rect=(0, 8, 14, 15), of="gray")
redraw.recolor(
    octopus, LAKITU,
    dict(black=INK, gray=vivid.YELLOW, white=vivid.YELLOW, goggles=WHITE, cloud=WHITE, shade=DROP),
    ["lakitu", "water"],
)

# Peach shares one gray between her hair and face, the other between her crown and dress
PEACH_FIGURE = redraw.Figure(
    octopus,
    GROUP,
    [16, 17, 74, 25, 26, 27, 28],
    keep=lambda e: (e.x >= 20 or e.frame in (25, 26, 27, 28)) and e.tile != HEART,
)
# a region renames only pixels still in the classes `of` names, so the face goes first
for f in (16, 74, 25, 26, 27, 28):
    PEACH_FIGURE.region("crown", f, rect=(0, 0, 14, 3), of="gray")
    PEACH_FIGURE.region("face", f, rect=(4, 5, 10, 9), of="gray white")
    PEACH_FIGURE.region("hair", f, rect=(0, 3, 14, 7), of="gray white")
    PEACH_FIGURE.region("dress", f, rect=(0, 8, 14, 17), of="gray white")
PEACH_FIGURE.region("crown", 17, rect=(0, 0, 15, 3), of="gray")
PEACH_FIGURE.region("face", 17, rect=(2, 5, 6, 9), of="gray white")
PEACH_FIGURE.region("hair", 17, rect=(0, 3, 15, 7), of="gray white")
PEACH_FIGURE.region("dress", 17, rect=(0, 8, 15, 15), of="gray white")
redraw.recolor(
    octopus,
    PEACH_FIGURE,
    dict(
        outline=INK, black=INK, crown=vivid.YELLOW, hair=vivid.YELLOW, face=vivid.SKIN,
        dress=vivid.PINK,
    ),
    ["peachhead", "dress"],
)

# the dither bubbles and the bag's water streaks are drawn in black, which is the bubbles' outline
FOAM_FIGURE = redraw.Figure(
    octopus,
    GROUP,
    poses.spans((71, 73), (164, 171)),
    keep=lambda e: e.frame in (71, 72, 73) or e.tile == 0x90,
)
redraw.recolor(
    octopus, FOAM_FIGURE, dict(outline=WHITE, black=WHITE, gray=WHITE, white=DROP), ["water"]
)

SCREENS = [octopus]
