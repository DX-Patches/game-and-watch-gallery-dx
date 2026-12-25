"""Manhole, Modern mode, in the style of the Modern games of Game & Watch Gallery 2 and 3: a blue
sky with white clouds, green grass islands over brown earth, blue water in the gaps, and every
character in its own colors.

Paper regions: E sky, F water, G the ground's paper, W what an outline encloses (clouds, Yoshi's
belly and eyes, the grass between a platform's outlines).

Yoshi is not a sprite but a block of background cells (7-12, 5-9) that the game redraws over the
platform scenery, so those cells show scenery in one frame and Yoshi in the next.
"""

import copy

import attrs, baseline, design, designs, overlay, poses, redraw, romdata
from vivid import DKJR_BROWN, DKJR_TAN, GOLD, GRASS, INK, LEAF, MARIO_RED, MARIO_SKIN, OVERALLS, RED, SKY, WHITE

EARTH = "#94501c"
WATER = "#0b5fd8"
RIPPLE = "#7ec0ff"
DEEP = "#1038a8"

PINK = "#ff5a8c"

manhole = baseline.baseline("manhole_m")

# Sprites drawn behind the background are the two upper covers only (05:6B13 sets attribute bit 7
# for objects 0 and 1 in Modern): flat bar or oval at x 56 or 104, y 40 + 0-16 or 32, + 0 or 4
# (05:6A96). These are every pixel those positions can cover, per cell.
BEHIND = {
    (6, 5): 0x7FFFFF7F7FFFFF7F,
    (7, 5): 0xFEFFFFFEFEFFFFFE,
    (12, 5): 0x7FFFFF7F7FFFFF7F,
    (13, 5): 0xFEFFFFFEFEFFFFFE,
    (6, 6): 0x7FFFFF7F7FFFFF7F,
    (7, 6): 0xFEFFFFFEFEFFFFFE,
    (12, 6): 0x7FFFFF7F7FFFFF7F,
    (13, 6): 0xFEFFFFFEFEFFFFFE,
    (6, 7): 0x7FFFFF7F7FFFFF7F,
    (7, 7): 0xFEFFFFFEFEFFFFFE,
    (12, 7): 0x7FFFFF7F7FFFFF7F,
    (13, 7): 0xFEFFFFFEFEFFFFFE,
    (6, 8): 0x000003070F1F3F7F,
    (7, 8): 0x0078FCFEFFFFFFFF,
    (12, 8): 0x001E3F7FFFFFFFFF,
    (13, 8): 0x0000C0E0F0F8FCFE,
    (6, 9): 0x7FFFFF7FFFFFFB00,
    (7, 9): 0xFFFFFFFFFEFEFCF8,
    (12, 9): 0xFFFFFFFF7F7F3F1F,
    (13, 9): 0xFEFFFFFEFFFFDF00,
    (6, 10): 0xF603380000000000,
    (7, 10): 0x00C0000000000000,
    (12, 10): 0x0003000000000000,
    (13, 10): 0x6FC01C0000000000,
}
manhole.behind_pixels = {
    cell: [[bool(mask >> (63 - (r * 8 + c)) & 1) for c in range(8)] for r in range(8)]
    for cell, mask in BEHIND.items()
}

manhole.bgpals, manhole.rules = [], []
# clouds, and Toad's miss mark
manhole.bg("sky", E=SKY, W=WHITE, L=WHITE, D=RED, K=INK)
# MISS and the score digits are rewritten in bank 0, so W is left out: it equals the paper
manhole.bg("hud", E=SKY, L=WHITE, D=RED, K=INK)
# the grass between outlines is as green as Yoshi's body, so enclosed white is green: the four
# colors of these cells (sky, green, earth, black) leave no room for his white there (yoshi_overlay.py)
manhole.bg("plat", E=SKY, W=GRASS, L=GRASS, D=EARTH, K=INK)
manhole.bg("ground", E=SKY, G=GRASS, W=GRASS, L=GRASS, D=LEAF, K=INK)
manhole.bg("water", first="F", F=WATER, E=WATER, L=RIPPLE, D=WHITE, K=INK)
# the top row of water has no ripples (L), so there L is Yoshi's body, which reaches into it
manhole.bg("water_top", first="F", F=WATER, E=WATER, L=GRASS, D=WHITE, K=INK)
# Yoshi with his white, in the cells beside and below the platform, which never show its earth; and the corner icon
manhole.bg("yoshi", E=SKY, L=GRASS, W=WHITE, D=INK, K=INK)
# the pause bar shows in the water's slot (the bar's colors there while it is out: attrs.py), so that
# its own slot is Mario's
manhole.pause_borrow = "water"

WATER_COLS = (5, 6, 7, 8, 11, 12, 13, 14)
GROUND_COLS = (0, 1, 2, 3, 4, 9, 10, 15, 16, 17, 18, 19)
WATER_CELLS = [(x, y) for x in WATER_COLS for y in (9, 10, 17)]
GROUND_CELLS = [(x, y) for x in GROUND_COLS for y in (9, 10, 17) if (x, y) != (0, 17)]
cells_of = lambda cells: " ".join("%d,%d" % c for c in cells)

manhole.paint("sky", rect=(0, 0, 19, 17))
manhole.paint("plat", rect=(0, 5, 19, 8))
manhole.paint("plat", rect=(0, 13, 19, 16))
manhole.paint("yoshi", cells="7,5 7,6 7,7 12,5 12,6 12,7")
manhole.paint("yoshi", rect=(7, 8, 12, 8))
manhole.paint("ground", rect=(0, 9, 19, 10))
manhole.paint("ground", rect=(0, 17, 19, 17))
manhole.paint("water", cells=cells_of(WATER_CELLS))
manhole.paint("water_top", cells=cells_of(c for c in WATER_CELLS if c[1] in (9, 17)))
manhole.paint("yoshi", cells="0,17")
manhole.paint("hud", rect=(15, 0, 17, 1))
manhole.paint("hud", cells="1,0 2,0")

# water and ground are seeded by whole cells (nothing enclosed to keep); the sky by single pixels
manhole.paper(cells=WATER_CELLS, region="F")
manhole.paper(cells=GROUND_CELLS, region="G")
manhole.paper(cells=[(0, 17)], region="E")
manhole.mark(
    "E", [(100, 28), (60, 50), (1, 1), (80, 100), (150, 100), (30, 100), (80, 130), (100, 150)]
)


# What the survey never saw, read from play: a Yoshi pose
UNSEEN_POSES = [
    (
        {
            (9, 7): 0x62,
            (10, 7): 0x63,
            (11, 7): 0x64,
            (8, 8): 0x65,
            (9, 8): 0x66,
            (10, 8): 0x67,
            (11, 8): 0x68,
            (8, 9): 0x69,
            (9, 9): 0x6A,
        },
        {
            0x62: "007800310003001b033b04340c0c7f72",
            0x63: "387834257ae39d91cdc9efe94f491f0b",
            0x64: "00c000e000e000c000b0f0f0fcfcfefe",
            0x65: "00000d0d1f1a1a10181815153f3f4f40",
            0x66: "ff93ffccff377b1cbfd83d141d2cbfc3",
            0x67: "bf14ffe0ff80ff50ef2fe424f878f0f0",
            0x68: "fe76f666fc7c80800000000000000000",
            0x69: "ebacd7a8ff80ff80ff807f403fbf0747",
            0x6A: "e301c101c101e121f3728f8cbcb3f9e4",
        },
    ),
]
CLOUD = (0x29, 0x2A)
# cells whose run-time tiles (MISS, score, GAME OVER) the survey never saw must stay in bank 0
# the corner icon (cell 0,17), whose tile EF the game draws anew for Game A, Game B and the title demo: its cell shows
# the bank-1 copy the engine keeps in Yoshi's colors (overlay.asm Icon), here Game A's look
ICON = ("########", "##WLLW##", "#LWLLWL#", "#LWWWWL#", "#W####W#", "##WWWW##", "##LWWL##", "########")
BANK0_ONLY = (
    [(x, y) for x in (15, 16, 17) for y in (0, 1)]
    + [(1, 0), (2, 0)]
    + [(x, 9) for x in (5, 6, 7, 8, 11, 12, 13, 14)]
)

_pristine = designs.Pristine(baseline.current.rom, romdata.NAMES.index("manhole_m"))
_map = _pristine.bgmap()
# Monty Mole, who comes out of one of the four islands from a score of 200: his blocks (yoshi_overlay.py)
MOLE_BLOCKS = [overlay.block_cells(baseline.current.rom, 5, e) for e in range(0x23, 0x40)]
MOLE_TILES = {t for cells in MOLE_BLOCKS for t in cells.values()} - {t for row in _map for t in row}
GROUND_TILES = {_map[y][x] for x, y in GROUND_CELLS} - {0x20, 0x21}
# single pixels whose region depends on the tile beside them: per tile, (column, row) -> region
TILE_FIX = {
    0x0A: {(0, 4): "W"},
    0xF8: {(0, 0): "E"},
    # the lying Yoshi's tail, whose outline is open at the ground: green under the overlay's white
    0xCC: {q: "W" for q in ((6, 3), (6, 4), (5, 5), (6, 5), (4, 6), (5, 6), (4, 7))},
}
# two of Yoshi's tiles that show beside the platform in one pose and over it in another, where green stands in for
# his white: green in both, under his sprites
GREEN_BOTH = (0x93, 0xFE)


def patched(frame, cells, data):
    """a copy of `frame` with map cells {(x, y): tile} and tile data {tile: 16 bytes in hex} set"""
    out = copy.copy(frame)
    out.__dict__.pop("cache", None)
    vram = bytearray(frame.vram)
    for t, hexdata in data.items():
        at = (t if t >= 128 else 256 + t) * 16
        vram[at : at + 16] = bytes.fromhex(hexdata)
    base = 0x1C00 if frame.io[0x40] & 8 else 0x1800
    for (x, y), t in cells.items():
        vram[base + y * 32 + x] = t
    out.vram = bytes(vram)
    return out


_sky = None


def sky_pixels():
    """{tile: {(column, row)}}: pixels of the tiles that ever show where a cover can pass behind the
    background. They must stay see-through (index 0), so enclosed white there is sky."""
    global _sky
    if _sky is None:
        frames = designs.frames_for(baseline.current.rom, romdata.NAMES.index("manhole_m"))
        frames += [patched(frames[0], cells, data) for cells, data in UNSEEN_POSES]
        _sky = {}
        for f in frames:
            m = f.bgmap()
            for (cx, cy), mask in manhole.behind_pixels.items():
                if not yoshi_beside_cover(cx, cy, m[cy][cx]):
                    _sky.setdefault(m[cy][cx], set()).update(
                        (c, r) for r in range(8) for c in range(8) if mask[r][c]
                    )
    return _sky


def yoshi_beside_cover(x, y, tile):
    """Yoshi's tiles in the covers' columns 7 and 12: in 478,000 frames of play no cover was ever drawn behind one of
    them"""
    return x in (7, 12) and 5 <= y <= 8 and tile != _map[y][x]


def check_hidden_sprites(frames):
    """design.Screen.check_hidden_sprites, but for Yoshi's tiles beside the covers"""
    s = manhole
    for fi, frame in enumerate(frames):
        m = frame.bgmap()
        for (x, y), mask in s.behind_pixels.items():
            t = m[y][x]
            if not s.attr[y][x] & 8 or (x, y) in s.patches or yoshi_beside_cover(x, y, t):
                continue
            old = frame.tile(t)
            new = s.bank1.get(t, old)
            pixels = [(r, c) for r in range(8) for c in range(8) if mask[r][c]]
            if any((old[r][c] == 0) != (new[r][c] == 0) for r, c in pixels):
                msg = (
                    "cell %d,%d tile %02X: a sprite passes behind the background here, "
                    "and re-indexing changes what hides it" % (x, y, t)
                )
                s.errors.setdefault(msg, [0, fi])[0] += 1


manhole.check_hidden_sprites = check_hidden_sprites


def yoshi_shoes(frame, m):
    """Yoshi's shoes are the only black masses in his art with a solid 3 x 3 core: those cores,
    grown through black pixels whose four neighbors are black (so the shoes keep a black outline)"""

    def black(x, y, around):
        return all(frame.tile(m[(y + b) // 8][(x + a) // 8])[(y + b) % 8][(x + a) % 8] == 3
                   for a, b in around)

    def his(x, y):
        cx, cy = x // 8, y // 8
        return 7 <= cx <= 12 and 5 <= cy <= 8 and m[cy][cx] != _map[cy][cx]

    core = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
    cross = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)]
    area = [(x, y) for y in range(40, 72) for x in range(56, 104)]
    todo = [(x, y) for x, y in area if his(x, y) and black(x, y, core)]
    shoes = set()
    while todo:
        x, y = todo.pop()
        if (x, y) not in shoes and his(x, y) and black(x, y, cross):
            shoes.add((x, y))
            todo += [(x + a, y + b) for a, b in cross[1:]]

    return shoes


def yoshi_dark(frame, m):
    """Yoshi's own dark-gray pixels in the platform rows: dark gray in his tiles where the
    platform has none, or where his own pixels lie on every side of it but one"""
    differs = lambda x, y: overlay.index_at(frame, m, x, y) != overlay.index_at(_pristine, _map, x, y)
    out = []
    for cy in range(5, 9):
        for cx in range(7, 13):
            t, t0 = m[cy][cx], _map[cy][cx]
            if t != t0:
                px, px0 = frame.tile(t), frame.tile(t0)
                out += [(cx * 8 + c, cy * 8 + r) for r in range(8) for c in range(8)
                        if px[r][c] == 2 and (px0[r][c] != 2 or sum(
                            differs(cx * 8 + c + a, cy * 8 + r + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))
                        ) >= 3)]
    return out


def mole(frame, m, sem):
    """Monty Mole: brown fur, in the earth's brown, and black lines, his paws' dark gray ones too. His
    muzzle's tan is sprites over the fur (yoshi_overlay.py)"""
    changed = {(x, y) for y in range(18) for x in range(20) if m[y][x] in MOLE_TILES}
    if not changed:
        return
    body = {c for c in changed if c[1] in (8, 16)}  # below the earth's crumbs all is his
    fur = overlay.enclosed(frame, m, changed)
    if body:
        # his paws stand on the strip of grass, which shuts them in from below
        cells = [(x * 8 + c, y * 8 + r) for x, y in body for r in range(8) for c in range(8)]
        open_sky = {q for q in cells if overlay.index_at(frame, m, *q) == 0 and q not in fur}
        todo = [q for q in open_sky if q[1] % 8 == 0 or q[0] in (8, 23, 136, 151)]
        while todo:
            x, y = todo.pop()
            if (x, y) in open_sky:
                open_sky.remove((x, y))
                todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
        fur |= open_sky  # what the sky does not reach

    for x, y in ((cx * 8 + c, cy * 8 + r) for cx, cy in changed for r in range(8) for c in range(8)):
        shade = overlay.index_at(frame, m, x, y)
        if shade == 1 or (x, y) in fur:
            sem[y][x] = "D"
        elif shade == 0:
            sem[y][x] = "E"
        elif (x // 8, y // 8) in body:
            sem[y][x] = "K"


def sky_pockets(frame, m, sem):
    """paper that Yoshi's back and the crumbs of earth shut in together: sky, not his body (his own outline
    alone does not enclose it) nor the platform's grass"""
    changed = {(x, y) for x in range(7, 13) for y in range(5, 9) if m[y][x] != _map[y][x]}
    if not changed:
        return []
    his = overlay.enclosed(frame, m, changed)
    grass = lambda x, y: overlay.index_at(_pristine, _map, x, y) == 0 and y < 48
    return [
        (x, y)
        for cx, cy in changed
        for y in range(cy * 8, cy * 8 + 8)
        for x in range(cx * 8, cx * 8 + 8)
        if sem[y][x] == "W" and overlay.index_at(frame, m, x, y) == 0 and (x, y) not in his and not grass(x, y)
    ]


def cheek(frame, m):
    """pixels of his white cheek where he leans over the ledge, whose crumbs of earth open it to the sky"""
    changed = {(x, y) for x in range(7, 13) for y in range(5, 10) if m[y][x] != _map[y][x]}
    if not any(y == 9 for _, y in changed):
        return []
    return [(x, y) for x, y in overlay.enclosed(frame, m, changed) if y // 8 == 8]


def classify(frame):
    """Paper regions of the frame, with what a flood from the seeds gets wrong put right (the water
    and ground leak into the sky, the dither of a cloud leaks the sky in, the miss marks touch)."""
    sem, m = design.Screen.classify(manhole, frame)
    for y in range(144):
        for x in range(160):
            cell = (x // 8, y // 8)
            leak = sem[y][x] == "F" and cell not in WATER_CELLS
            leak = leak or sem[y][x] == "G" and cell not in GROUND_CELLS
            if leak:
                sem[y][x] = "E"  # the water and the ground end on cell edges
            elif sem[y][x] == "G" and m[y // 8][x // 8] in GROUND_TILES:
                if y // 8 in (9, 17) and y % 8 < 2 or y // 8 == 10 and y % 8 >= 5:
                    sem[y][x] = "E"  # the ragged edge of the strip shows the sky
            elif sem[y][x] == "W" and y // 8 in (5, 6, 7, 8, 13, 14, 15, 16):
                near = [
                    frame.tile(m[b // 8][a // 8])[b % 8][a % 8]
                    for a in range(max(x - 1, 0), min(x + 2, 160))
                    for b in range(max(y - 1, 0), min(y + 2, 144))
                ]
                if near.count(2) >= 3:
                    sem[y][x] = "E"  # a gap among the hanging earth shows the sky

    for x, y in sky_pockets(frame, m, sem):
        sem[y][x] = "E"
    for x, y in yoshi_shoes(frame, m):
        sem[y][x] = "D"
    for x, y in yoshi_dark(frame, m):
        sem[y][x] = "K"  # dark gray on his body is a line, not a crumb of earth
    for cy in range(18):
        for cx in range(20):
            for (c, r), region in TILE_FIX.get(m[cy][cx], {}).items():
                sem[cy * 8 + r][cx * 8 + c] = region
            if m[cy][cx] in GREEN_BOTH:
                for y in range(cy * 8, cy * 8 + 8):
                    sem[y][cx * 8 : cx * 8 + 8] = ["L" if v == "W" else v for v in sem[y][cx * 8 : cx * 8 + 8]]
            for c, r in sky_pixels().get(m[cy][cx], ()):
                if sem[cy * 8 + r][cx * 8 + c] == "W":
                    sem[cy * 8 + r][cx * 8 + c] = "E"

    for x, y in cheek(frame, m):
        sem[y][x] = "W"
    mole(frame, m, sem)
    for y, row in enumerate(ICON):
        sem[136 + y][:8] = row.replace("#", "K")
    for cy in range(18):
        for cx in range(19):
            if (m[cy][cx], m[cy][cx + 1]) == CLOUD:
                for y, (left, right) in designs.cloud_rows(sem, cx, cy).items():
                    for x in range(left, right + 1):
                        if sem[y][x] in "EW":
                            sem[y][x] = "W"

    return sem, m


manhole.classify = classify


# Sprites: every entry of every pose gets its palette (poses.paint), as the people share tiles.
manhole.objpals, manhole.sprite_rules = [], []
# Toad, re-indexed: red cap with white spots and a white face over a blue vest, black outline
manhole.obj("toad", " ".join((WHITE, RED, INK)))
manhole.obj("vest", " ".join((WHITE, OVERALLS, INK)))
# Mario, re-indexed, in Gallery 2's three colors: red cap, shirt and shoes, black overalls
manhole.obj("mario", " ".join((MARIO_RED, MARIO_SKIN, INK)))
# Donkey Kong Jr.: his art's white (eyes and chest) is white, its gray (face and limbs) tan
manhole.obj("dkjr", " ".join((WHITE, DKJR_TAN, DKJR_BROWN)))
# Yoshi's tongue (the long pole) and the hearts
manhole.obj("tongue", " ".join((WHITE, PINK, INK)))
# the covers and Mario's falling sparks
manhole.obj("gold", " ".join((WHITE, GOLD, INK)))
manhole.obj("splash", " ".join((WHITE, RIPPLE, DEEP)))

GROUP = 5
give = poses.Painter(manhole, GROUP).give
SPLASH_TILES = {0x4A, 0x4D, 0x22}  # sweat and splash drops
GOLD_TILES = {0x4C}


def cast(palette, frames):
    """a whole figure in one palette and its drops and sparks in theirs; with palette None only
    the drops and sparks (the figure is recolored by redraw)"""
    for f in frames:
        found = poses.entries(GROUP, [f])
        give("splash", [e for e in found if e.tile in SPLASH_TILES])
        give("gold", [e for e in found if e.tile in GOLD_TILES])
        if palette:
            give(palette, [e for e in found if e.tile not in SPLASH_TILES | GOLD_TILES])


MARIO_POSES = poses.spans((19, 29), 36, 37, (115, 125))
TOAD_POSES = poses.spans((0, 8), 32, 33, (78, 104))
cast(None, TOAD_POSES)
DKJR_POSES = poses.spans((9, 18), 34, 35, (105, 114))
cast(None, DKJR_POSES)
cast(None, MARIO_POSES)
cast("tongue", poses.spans((38, 69)))  # the tongue, short or long, and the hearts (48, 49)
cast("gold", poses.spans(30, 31, 126, 127))
cast("splash", poses.spans((70, 77)))

# Mario's black is both his outline and the fill of his cap, hair and overalls, so his tiles get
# new indexes (redraw.py). Regions are in pose pixels; mirrored and repeated poses get the same.
mario = redraw.Figure(manhole, GROUP, MARIO_POSES, skip=SPLASH_TILES | GOLD_TILES)
INSIDE = "black gray white"  # every class but the outline
# walking (19-23): the cap is the top four rows, the body starts under the chin
mario.region("cap", 19, rect=(0, 0, 15, 3), of=INSIDE)
mario.region("overalls", 19, rect=(0, 9, 15, 15), of="black")
mario.region("shoes", 19, rect=(0, 13, 9, 15), of="gray white")
mario.region("cap", 21, rect=(0, 0, 15, 3), of=INSIDE)
mario.region("overalls", 21, rect=(0, 9, 15, 15), of="black")
mario.region("overalls", 21, rect=(0, 8, 5, 8), of="black")  # the front shoulder
mario.region("shoes", 21, rect=(12, 12, 15, 15), of="gray white", pixels="2,12 3,12")
mario.region("cap", 22, rect=(0, 0, 15, 3), of=INSIDE)
mario.region("overalls", 22, rect=(0, 8, 15, 15), of="black")
mario.region("shoes", 22, rect=(3, 11, 6, 13), of="gray white")
mario.region("shoes", 22, rect=(9, 13, 11, 14), of="gray white")
# sitting in the water with both hands up (24-25): the cap between the hands, the face under it
mario.region("cap", 24, rect=(3, 4, 14, 7), of="black gray")
mario.region("overalls", 24, rect=(0, 10, 15, 15), of="black")
mario.region("black", 24, pixels="6,10 7,10", of="overalls")  # the closed eyes
# tumbling (26-29) and falling (36-37), one hand up
mario.region("cap", 27, rect=(4, 0, 14, 3), of=INSIDE)
mario.region("overalls", 27, rect=(0, 9, 15, 16), of="black")
mario.region("shoes", 27, rect=(8, 15, 12, 19), of="gray white")
mario.region("cap", 36, rect=(4, 0, 14, 2), of=INSIDE)
mario.region("overalls", 36, rect=(0, 9, 15, 16), of="black")
mario.region("shoes", 36, rect=(4, 16, 9, 19), of="gray white")
# the shirt: his chest, above the overalls
mario.region("shirt", 19, rect=(0, 9, 15, 10), of="overalls")
mario.region("overalls", 19, pixels="7,9")  # a strap
mario.region("shirt", 21, rect=(0, 8, 15, 10), of="overalls")
mario.region("shirt", 22, rect=(0, 8, 15, 10), of="overalls")
mario.region("shirt", 24, rect=(0, 10, 15, 11), of="overalls")
mario.region("shirt", 27, rect=(0, 9, 15, 10), of="overalls")
mario.region("shirt", 36, rect=(0, 9, 15, 10), of="overalls")
MARIO_COLORS = dict(outline=INK, black=INK, cap=MARIO_RED, gray=MARIO_SKIN, white=MARIO_SKIN, overalls=INK,
                    shirt=MARIO_RED, shoes=MARIO_RED)
redraw.recolor(manhole, mario, MARIO_COLORS, ["mario"])

# Toad's black is his outline and the fill of his cap and vest, and his cap's spots are the white:
# the cap's black becomes red and its spots stay white, about half red as Gallery 2 and 3 draw it
toad = redraw.Figure(manhole, GROUP, TOAD_POSES, skip=SPLASH_TILES | GOLD_TILES)
for f in (0, 1, 2):  # walking: cap rows 2-6, its rim row 7, the face rows 8-9, the body from 10
    toad.region("cap", f, rect=(0, 0, 15, 6), of="black gray")
    toad.region("spots", f, rect=(0, 0, 15, 7), of="white")
    toad.region("vest", f, rect=(0, 10, 15, 13), of="black")
# falling head first: the feet at the top, the cap from row 8 down
toad.region("vest", 4, rect=(0, 3, 15, 7), of="black")
toad.region("cap", 4, rect=(0, 8, 15, 15), of="black gray")
toad.region("spots", 4, rect=(0, 8, 15, 15), of="white")
for f in (6, 7):  # turning: cap rows 3-7, the face rows 8-10, the body from 11
    toad.region("cap", f, rect=(0, 0, 15, 7), of="black gray")
    toad.region("spots", f, rect=(0, 0, 15, 7), of="white")
    toad.region("vest", f, rect=(0, 11, 15, 13), of="black")
toad.region("cap", 32, rect=(0, 0, 15, 4), of="black gray")
toad.region("spots", 32, rect=(0, 0, 15, 4), of="white")
toad.region("vest", 32, rect=(0, 8, 15, 12), of="black")
# the shine on the black cap's edge would be a gap in the cap's outline
for f, edge in ((0, "10,2 12,4"), (1, "10,2 12,4"), (2, "10,2 12,4"), (4, "11,8"), (6, "10,3 12,5"),
                (7, "11,3 13,5"), (32, "11,0 13,2")):
    toad.region("outline", f, pixels=edge)
TOAD_COLORS = dict(outline=INK, black=INK, cap=RED, spots=WHITE, gray=WHITE, white=WHITE,
                   vest=OVERALLS)
redraw.recolor(manhole, toad, TOAD_COLORS, ["toad", "vest"])


# Donkey Kong Jr.: dark brown fur and outline, a tan face and limbs, white eyes and chest. That is the
# art's own order of shades, so every tile keeps its indexes and stays in bank 0.
dkjr = redraw.Figure(manhole, GROUP, DKJR_POSES, skip=SPLASH_TILES | GOLD_TILES, outline=False)
DKJR_COLORS = dict(black=DKJR_BROWN, gray=DKJR_TAN, white=WHITE)
redraw.recolor(manhole, dkjr, DKJR_COLORS, ["dkjr"])
redraw.keep_in_bank_0(manhole, [dkjr])


# A miss mark is the head of whoever fell, drawn into cells 4, 6 and 8 of rows 0-1 (the engine
# gives each head its palette as the game draws it: attrs.py). `hud` has `sky`'s colors, so its
# slot is free for Donkey Kong Jr.; Mario has the pause bar's.
marks = attrs.Marks(manhole, group=5, cells=(4, 0, 9, 1))
marks.merge("hud", into="sky")
marks.head(
    "Toad", (0x07, 0x08, 0x16, 0x17),
    palette="sky",
    letters=dict(s=SKY, r=RED, w=WHITE, k=INK),
    paint=[
        "ssssskkkkkssssss",
        "ssskkrrrrrkkssss",
        "sskrrrrrrrrrksss",
        "skrwwwwwrrrrrkss",
        "skrwwwwwrrrrrrks",
        "krrwwwwwrrrrrwks",
        "krrwwwwwrrrrwwwk",
        "krrrrrrrrrrrwwwk",
        "krrrrrrrrrrrwwwk",
        "krrrkkkkkkrrrrrk",
        "krrkwkwwkwkkrrkk",
        "krkwkkwwkkwkkrks",
        "krkwwkwwkwwkrrks",
        "skkwwwwwwwwkrkss",
        "sskkwwrrwwkkksss",
        "sssskkkkkkksssss",
    ],
)
marks.head(
    "Donkey Kong Jr.", (0x1B, 0x28, 0x2B, 0x37),
    colors=[SKY, WHITE, DKJR_TAN, DKJR_BROWN],
    slot=1,
    letters=dict(s=SKY, w=WHITE, t=DKJR_TAN, k=DKJR_BROWN),
    paint=[
        "ssssssssssssssss",
        "ssssskkkkkssssss",
        "sssskkkkkkksssss",
        "ssskkttkttkkssss",
        "sssktktttktkssss",
        "skkktwktkwtkkkss",
        "ktkktwktkwtkktks",
        "ktkktttttttkktks",
        "ktkkttktkttkktks",
        "kkkttttkttttkkks",
        "kkkttttkttttkkks",
        "skkttkkkkkttkkss",
        "skktktttttktkkss",
        "kksktttttttkskks",
        "kkskktttttkkskks",
        "kkskkkkkkkkkskks",
    ],
)
marks.head(
    "Mario", (0x38, 0x39, 0x3A, 0x3B),
    colors=[SKY, MARIO_RED, MARIO_SKIN, INK],
    slot=designs.PAUSE_PALETTE,
    letters=dict(s=SKY, r=MARIO_RED, n=MARIO_SKIN, k=INK),
    paint=[
        "sssskkkkksssssss",
        "ssskrrrrrkksssss",
        "ssskrrrrrrrkssss",
        "skkkkkkrrrrrksss",
        "kkkkkkkkkkrrrkss",
        "skkknnnnkkkkrkss",
        "sssknnnknnnkkrks",
        "skkknnknnnnkkkkk",
        "kknnnnkknnkkknnk",
        "knnnnnnnnnkkknnk",
        "knnnnnnnknnknnnk",
        "sknnnnkkkknnnnkk",
        "sskkkkkkkknnnknk",
        "sskkkkkkknnnnkks",
        "sssknnnnnnnkksss",
        "sssskkkkkkksssss",
    ],
)


def check_animated_tiles(frames):
    """the engine copies the corner icon to bank 1 as the game redraws it (ICON)"""
    design.Screen.check_animated_tiles(manhole, frames)
    for message in [m for m in manhole.errors if m.startswith("cell 0,17 ")]:
        del manhole.errors[message]


manhole.check_animated_tiles = check_animated_tiles


def compile_with_hud(frames):
    """compile against the poses the survey never saw, too"""
    extra = [patched(frames[0], cells, data) for cells, data in UNSEEN_POSES]
    extra += [patched(frames[0], cells, {}) for cells in MOLE_BLOCKS]
    s = design.Screen.compile(manhole, frames + extra)
    wrong = [cell for cell in BANK0_ONLY if s.attr[cell[1]][cell[0]] & 8]
    if wrong:
        raise design.DesignError(
            "manhole_m: cells %s must stay in bank 0 (the game rewrites their tiles)"
            % " ".join("%d,%d" % c for c in wrong)
        )
    return s


manhole.compile = marks.compile(compile_with_hud)

SCREENS = [manhole]
