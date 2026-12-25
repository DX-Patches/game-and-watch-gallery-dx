"""Oil Panic, Modern mode, in the style of the Modern games of Game & Watch Gallery 2 and 3: a
castle room on top, the castle seen from outside below, and every character in its own colors.

Paper regions: E sky, F the room's wall, W what an outline encloses (clouds, bricks, stone).
Eight BG palettes serve both scenes: one for the room and its side panels, one for the sky (with
Bowser's smoke), three for the castle and the ground, one for each bystander, the pause bar.
"""

import attrs, baseline, bgstream, companions, design, designs, floats, poses, redraw, romdata
from vivid import (
    DKJR_BROWN, DKJR_TAN, GOLD, GRASS, INK, LEAF, LUIGI_GREEN, MARIO_RED, MARIO_SKIN, RED, SKY, WHITE, YOSHI_GREEN,
)

WALL = "#fff0d0"
STONE = "#d0d0e8"
ARCH = "#505890"

ORANGE = "#ff7b00"
FLAME = "#ff5a00"
YELLOW = "#ffe840"
STEEL = "#7ec0ff"

oil = baseline.baseline("oil_m")
# only Bowser stands behind the background, at the castle's top; the survey's one other cell, on the cloud at the
# left, was never covered in 359,000 frames of play
oil.behind_pixels = {
    c: mask for c, mask in designs.behind_pixels(romdata.NAMES.index("oil_m"), 20).items() if c != (2, 8)
}
oil.bgpals, oil.rules = [], []

# the room and the black side panels (SCORE, the digits, MISS, the miss marks): the digits are
# rewritten in bank 0, so the wall (paper) and the lettering (enclosed white) are one color
oil.bg("room", F=WALL, W=WALL, L=GOLD, D=RED, K=INK)
# W is the sky here: the smoke strokes, GAME OVER and the bonus block (from 200 points) are
# rewritten by the game in bank 0 only. Their gold (L) and white (D) keep the game's indexes; the
# clouds are re-indexed to D (see classify), so the sky needs no palette of its own.
oil.bg("sky", E=SKY, W=SKY, L=GOLD, D=WHITE, K=INK)
oil.bg("castle", E=SKY, W=STONE, L=STONE, D=ARCH, K=INK)
# Bowser stands behind the top tier: its stone (W) must stay index 0 so he shows through it
oil.bg("castle_top", first="W", E=SKY, W=STONE, D=ARCH, K=INK)
oil.bg("ground", E=SKY, W=GRASS, L=GRASS, D=LEAF, K=INK)
# the bystanders' tiles are streamed in bank 0, so the ROM's own data is re-indexed (BYSTANDERS
# below): the ground keeps L and D, the figure gets W and K
oil.bg("by_dkjr", W=DKJR_TAN, L=GRASS, D=LEAF, K=DKJR_BROWN)
oil.bg("by_luigi", W=MARIO_SKIN, L=GRASS, D=LEAF, K=INK)
oil.pause_rows = [[designs.PAUSE_PALETTE] * 32] * len(baseline.PAUSE_ROWS)

oil.paint("sky", rect=(0, 7, 19, 17))
oil.paint("castle", rect=(6, 10, 14, 14))
oil.paint("castle", rect=(5, 15, 14, 17))
oil.paint("castle_top", rect=(7, 10, 9, 10))
# a cloud beside the castle
oil.paint("sky", cells="13,10 14,10")
oil.paint("ground", rect=(0, 15, 4, 17))
oil.paint("ground", rect=(15, 15, 19, 17))
oil.paint("room", rect=(0, 0, 19, 6))
oil.paint("room", cells="0,17")
oil.paint("by_dkjr", rect=(2, 16, 3, 17))
oil.paint("by_luigi", rect=(16, 16, 17, 17))

oil.mark("F", [(80, 20)])
oil.mark("E", [(20, 70), (140, 70)])

CLOUD = (0x7C, 0x7D)


def classify(frame):
    """what a flood gets wrong: the dither outline of a cloud leaks the sky in, so each pixel row
    between a cloud's ends is cloud, and a cloud is D (white in the sky palette); and the castle's
    top step, which castle_top has no room for"""
    sem, m = design.Screen.classify(oil, frame)
    for cy in range(18):
        for cx in range(19):
            if (m[cy][cx], m[cy][cx + 1]) == CLOUD:
                for y, (left, right) in designs.cloud_rows(sem, cx, cy).items():
                    for x in range(left, right + 1):
                        sem[y][x] = "D"

    for cy in range(18):
        for cx in range(20):
            if m[cy][cx] in CLOUD:
                for y in range(cy * 8, cy * 8 + 8):
                    for x in range(cx * 8, cx * 8 + 8):
                        if sem[y][x] in "WL":
                            sem[y][x] = "D"

    for cx in (7, 8, 9):
        for y in range(80, 88):
            for x in range(cx * 8, cx * 8 + 8):
                if sem[y][x] == "L":
                    sem[y][x] = "D"  # castle_top has no room for the highlight
                elif sem[y][x] == "E" and cx == 8 and y == 80:
                    sem[y][x] = "W"  # Bowser shows through the sky above the step

    return sem, m


oil.classify = classify

# the brothers keep one color order: tile 88 (a leg both draw) has one bank-1 copy per state
oil.objpals, oil.sprite_rules = [], []
oil.obj("mario", " ".join((MARIO_RED, MARIO_SKIN, INK)))
oil.obj("luigi", " ".join((LUIGI_GREEN, MARIO_SKIN, INK)))
oil.obj("yoshi", " ".join((WHITE, YOSHI_GREEN, INK)))
oil.obj("red", " ".join((WHITE, MARIO_RED, INK)))
oil.obj("bowser", " ".join((WHITE, ORANGE, INK)))
oil.obj("fire", " ".join((YELLOW, FLAME, INK)))
oil.obj("dkjr", " ".join((WHITE, DKJR_TAN, DKJR_BROWN)))
oil.obj("splash", " ".join((WHITE, STEEL, INK)))
oil.sprite("splash", range(256))

GROUP = 9
painter = poses.Painter(oil, GROUP)
give, cast = painter.give, painter.cast
RODS = {0x1F}
# the jump's column at his far side: two flying drops, then his gloved hand (tile 2B), which is drawn as his
SWEAT = {0x25, 0x28}
SPARK = {0x09}


MARIO_POSES = poses.spans((0, 9), 30, 62, (32, 40), (139, 141), (159, 183))
LUIGI_POSES = poses.spans((153, 158), 49, 50)
for f in MARIO_POSES + LUIGI_POSES:
    found = poses.entries(GROUP, [f])
    give("splash", [e for e in found if e.tile in SWEAT | RODS])
    give("fire", [e for e in found if e.tile in SPARK])
# the can shares tiles with his hands and head, so it is his: red, with a light shine (the spin's pails are see-through)
mario_fig = redraw.Figure(oil, GROUP, MARIO_POSES, skip=SWEAT | RODS | SPARK, outline=False)
luigi_fig = redraw.Figure(oil, GROUP, LUIGI_POSES, skip=SPARK, outline=False)
figures = {"mario": mario_fig, "luigi": luigi_fig}

# Boxes in pose coordinates, inclusive; a fifth item overrides the classes a box takes. The Game Boy's art draws the
# shirt light and the overalls black, so a torso box makes its light pixels shirt, and hands boxes make them skin again,
# as they do the overalls' buttons. Mirrored and repeated poses show the same tiles.
REGIONS = {
    "mario": {
        # front, in the room, a bucket in each hand; 9:0 and 9:9 are him half off the room's edge
        0: {"shoes": [(1, 19, 6, 23)]},
        # the gray under his mouth (a whole row, then the neck) is his collar: shirt
        1: {"torso": [(9, 10, 22, 15)],
            "hands": [(4, 8, 8, 12), (23, 8, 27, 12)],
            "buttons": [(12, 14, 13, 15), (17, 14, 18, 15)],
            "shoes": [(7, 16, 11, 21), (18, 19, 23, 22)]},
        # looking up: the cap above his eyes, its shaded side too
        2: {"cap": [(7, 1, 15, 4), (11, 3, 13, 3, "black"), (12, 4, 13, 4, "black"),
                    (13, 1, 14, 3, "black")],
            "torso": [(5, 10, 18, 15)], "buttons": [(10, 14, 11, 15), (15, 14, 16, 15)],
            "shoes": [(6, 19, 11, 23), (16, 18, 22, 22)]},
        # from behind, in the room: the dome is his cap
        169: {"cap": [(5, 2, 16, 9)], "torso": [(4, 11, 20, 14)],
              "hands": [(0, 8, 4, 12), (19, 8, 24, 12)],
              "shoes": [(18, 15, 22, 19), (5, 19, 10, 22)]},
        # jumping
        30: {"cap": [(5, 0, 15, 3)], "torso": [(4, 9, 15, 14)],
             "buttons": [(8, 12, 9, 13), (11, 13, 12, 14)],
             "hands": [(0, 8, 3, 12), (8, 8, 13, 10)],
             "shoes": [(0, 14, 4, 19), (10, 19, 15, 23)]},
        # in profile at the castle window: holding the can, then swinging it out
        32: {"cap": [(10, 0, 18, 4)], "can": [(2, 7, 8, 14)], "torso": [(9, 11, 19, 15)],
             "hands": [(5, 14, 9, 15)]},
        33: {"cap": [(7, 0, 15, 4)], "can": [(0, 10, 6, 17)], "torso": [(7, 11, 16, 15)],
             "hands": [(4, 11, 7, 12)]},
        34: {"cap": [(10, 0, 18, 4)], "can": [(3, 10, 10, 19)], "torso": [(8, 10, 19, 15)]},
        178: {"cap": [(10, 0, 18, 4)], "can": [(2, 7, 8, 13)], "torso": [(9, 10, 19, 15)],
              "hands": [(5, 14, 9, 15)]},
        179: {"cap": [(7, 0, 15, 4)], "can": [(0, 10, 4, 17)], "torso": [(5, 10, 16, 15)],
              "hands": [(5, 10, 9, 14)]},
        180: {"cap": [(10, 0, 18, 4)], "can": [(3, 10, 10, 19)], "torso": [(6, 9, 19, 15)],
              "hands": [(7, 10, 12, 12)]},
        # small, at the castle window at the start of a game
        139: {"cap": [(4, 0, 13, 4)], "torso": [(2, 11, 13, 17)],
              "hands": [(1, 15, 5, 17), (12, 14, 14, 17)], "shoes": [(3, 19, 13, 21)]},
        140: {"cap": [(3, 0, 10, 3), (4, 4, 5, 4)], "torso": [(2, 11, 13, 17)],
              "hands": [(1, 15, 5, 17), (12, 14, 14, 17)]},
        # cheering, one arm up
        141: {"cap": [(3, 0, 10, 3), (4, 4, 5, 4)],
              "torso": [(2, 11, 12, 16), (12, 7, 14, 11, "white")],
              "hands": [(3, 12, 6, 14)], "shoes": [(5, 18, 7, 20)]},
        # the spin (A or B), both pails raised by his head: see-through; 9:160-163 draw the same tiles
        159: {"cap": [(8, 3, 11, 4)], "pail": [(0, 4, 4, 11), (13, 4, 15, 11)],
              "torso": [(2, 12, 11, 16)], "hands": [(1, 11, 5, 13)],
              "shoes": [(4, 19, 11, 23)]},
    },
    "luigi": {
        153: {"cap": [(4, 0, 14, 4)], "torso": [(0, 11, 14, 15)], "hands": [(0, 11, 4, 15)],
              "buttons": [(6, 13, 7, 14)],
              "shoes": [(1, 20, 6, 23), (8, 20, 14, 23)]},
        154: {"shoes": [(11, 16, 15, 21)]},
    },
}
CLASSES = {"cap": "gray white", "shoes": "gray white", "can": "gray", "pail": "gray white", "torso": "gray white",
           "hands": "shirt", "buttons": "shirt"}
for who, by_pose in REGIONS.items():
    for f, parts in by_pose.items():
        for cls in ("cap", "can", "pail", "shoes", "torso", "hands", "buttons"):
            for x0, y0, x1, y1, *of in parts.get(cls, []):
                figures[who].region(
                    {"torso": "shirt", "buttons": "hands"}.get(cls, cls), f, rect=(x0, y0, x1, y1),
                    of=of[0] if of else CLASSES[cls],
                )


# in the spin the back of his cap is red in every frame, down to the pixel under it; 9:161 and 9:162 add the pail's left
# side (tile 00)
mario_fig.region("cap", 159, pixels="9,5 10,5 11,5 10,6 11,6 10,7 11,7 11,8", of="gray white")
mario_fig.region("pail", 162, rect=(7, 4, 7, 10), of="gray white")


def tile_region(fig, cls, tile, cells):
    """class `cls` for the tile pixels (row, column) `cells` of `tile`, in every pose that draws
    them, so no two poses vote differently"""
    for f, pose in fig.poses.items():
        pts = []
        for y in range(pose.height):
            for x in range(pose.width):
                s = pose.source[y][x]
                if s and fig.key(pose.entries[s[0]])[0] == tile and (s[1], s[2]) in cells:
                    pts.append((x, y))
        if pts:
            fig.region(cls, f, pixels=pts)


def cells(text):
    return {tuple(int(v) for v in p.split(",")) for p in text.split()}


# behind his ear, under the cap, is the cap's red (the window heads too); the row under his chin is his neck, so the
# shirt starts below it; the light patches on his back are the shirt
tile_region(mario_fig, "cap", 0x08, cells("5,2 5,3 5,4 6,3 6,4 7,3 7,4"))
tile_region(mario_fig, "hands", 0x0B, cells("2,0 2,1 2,2 2,3 3,0 3,4"))
tile_region(mario_fig, "hands", 0x0A, cells("2,5 2,6 2,7 3,7"))
tile_region(mario_fig, "hands", 0x1B, cells("2,5 2,6 2,7 3,7"))
tile_region(mario_fig, "hands", 0x3B, cells("2,3 2,4 2,5 2,6 3,2"))
tile_region(mario_fig, "shirt", 0x13, cells("4,4 4,5 4,6 5,4 5,5 6,4"))
tile_region(mario_fig, "shirt", 0x15, cells("5,0 6,0"))
# Luigi running off: the two light pixels under his chin are his neck, as Mario's, not a green collar
tile_region(luigi_fig, "hands", 0x80, cells("3,5 3,6"))
# his forehead under the brim is skin, and so is the see-through pixel in it, where the leaves would show; the patch
# beside his head is cap; two pixels down his front and one at his back are shirt
tile_region(luigi_fig, "hands", 0x70, cells("3,4 3,5 4,4 4,5 4,6"))
tile_region(luigi_fig, "hands", 0x71, cells("4,0"))
tile_region(luigi_fig, "cap", 0x71, cells("5,3 5,4 6,4"))
tile_region(luigi_fig, "shirt", 0x80, cells("4,3 7,3"))
tile_region(luigi_fig, "shirt", 0x81, cells("2,3"))
assert luigi_fig.pixels[(0x70, None)][3][6] == 0
luigi_fig.pixels[(0x70, None)][3][6] = 2  # the tile's own gray, which LOOK makes skin
LOOK = {"outline": INK, "black": INK, "gray": MARIO_SKIN, "white": MARIO_SKIN, "hands": MARIO_SKIN}
for (who, fig), color in zip(figures.items(), (MARIO_RED, LUIGI_GREEN)):
    redraw.recolor(oil, fig, dict(LOOK, cap=color, shoes=color, shirt=color, can=MARIO_RED, pail=None), [who])
oil.opaque_fills = {
    (e.bank, e.addr): {(3, 6)} for p in luigi_fig.poses.values() for e in p.entries if e.tile == 0x70
}
# the spin's pails are see-through (pail=None above)
pail_pixels = {
    t: {(r, c) for r in range(8) for c in range(8) if g[r][c] == "pail"} for t, g in mario_fig.tile_classes().items()
}
oil.clears = {
    (e.bank, e.addr): pail_pixels[mario_fig.key(e)]
    for p in mario_fig.poses.values()
    for e in p.entries
    if pail_pixels.get(mario_fig.key(e))
}


def rungs(width, levels):
    """the bucket gauge's own drawing (tiles 20-22): a black rung 2, 4 and 6 lines above the pail's bottom"""
    return [[3 if r in (4, 2, 0)[:levels] and c < width else 0 for c in range(8)] for r in range(8)]


# The game draws no buckets in the spin (0F:4994 is skipped), so the raised pails show their levels as the gauge does:
# left C213, right C214, by position (C20D & 3, poses 9:160-163); the rungs start at y 33
WIDE, NARROW = [rungs(4, n) for n in (1, 2, 3)], [rungs(1, n) for n in (1, 2, 3)]
LEFT, RIGHT = 0xC213, 0xC214
floats.gauge(oil, gate=(0xC20C, 3), pick=(0xC20D, 3), palette="splash", rows=[
    [(43, 33, LEFT, WIDE), (56, 33, RIGHT, NARROW)],
    [(62, 33, LEFT, NARROW), (72, 33, RIGHT, WIDE)],
    [(84, 33, LEFT, WIDE), (97, 33, RIGHT, NARROW)],
    [(103, 33, LEFT, NARROW), (113, 33, RIGHT, WIDE)],
])

cast("splash", poses.spans((10, 29), (41, 48), 96, 97, 112, 124, 125))
cast("red", poses.spans(142, 143))  # Mario from behind as he climbs in at the window: his shoes' soles
cast("bowser", [144])  # never drawn: a piece of Bowser
cast("yoshi", poses.spans(31, (63, 70), (80, 86), 126, 127))
cast("red", poses.spans((71, 79), (87, 95), (121, 123)))
cast("bowser", poses.spans((53, 58)))
cast("fire", poses.spans((59, 61), (98, 111), (113, 120), (128, 138)))

# Donkey Kong Jr. running off: dark brown fur and outline, a tan face and limbs, white eyes and chest
# (the art's own order of shades, so every tile keeps its indexes); the spark is the brothers'
DKJR_POSES = poses.spans((145, 152), 51, 52)
give("fire", [e for e in poses.entries(GROUP, DKJR_POSES) if e.tile in SPARK])
dkjr = redraw.Figure(oil, GROUP, DKJR_POSES, skip=SPARK, outline=False)
DKJR_COLORS = dict(black=DKJR_BROWN, gray=DKJR_TAN, white=WHITE)
redraw.recolor(oil, dkjr, DKJR_COLORS, ["dkjr"])
# never drawn: pieces of other games in this tile set (some show tile 88, Mario's and Luigi's legs)
cast("splash", poses.spans((184, 229)))


# The bystanders' art gives the figure's light parts the ground's index and the game streams it
# in bank 0, so its ROM data is re-indexed: the ground keeps L and D, the figure takes W and K.
# who: (first BG tile, its descriptors in bank 1: a top and a bottom one per look)
BYSTANDERS = {"dkjr": (0x50, 0x6F36), "luigi": (0x54, 0x712E)}
STATE = romdata.NAMES.index("oil_m")
# an uncompressed copy of the state's tile set, whose load is each bystander's first look; the
# bank's first byte is its own number, which the game's bank helpers read back from $4000
TILESET_BANK, TILESET_ADDRESS = 0x1F, 0x4001


def bystander_block(top, bottom):
    """two descriptors' data -> 16x16 indexes (tiles n, n+1 over n+2, n+3)"""
    g = [[0] * 16 for _ in range(16)]
    for k, data in enumerate((top[:16], top[16:], bottom[:16], bottom[16:])):
        for y, row in enumerate(bgstream.pixels(data)):
            g[(k // 2) * 8 + y][(k % 2) * 8 : (k % 2) * 8 + 8] = row
    return g


def pieces(points):
    """4-connected groups of a set of pixels"""
    left, out = set(points), []
    while left:
        todo, group = [left.pop()], set()
        while todo:
            x, y = todo.pop()
            group.add((x, y))
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if q in left:
                    left.remove(q)
                    todo.append(q)
        out.append(group)
    return out


# who: [(rows of his cells, letter, the palette index that is this color there)], see compile_streamed
LINE_COLORS = {"dkjr": [(range(3, 7), "W", 2)], "luigi": [(range(0, 4), "G", 0), (range(4, 8), "G", 2)]}


def outside(passable):
    """pixels reachable from the block's edge through pixels passable(x, y)"""
    seen = set()
    todo = [(x, y) for x in range(16) for y in (0, 15)]
    todo += [(x, y) for y in range(16) for x in (0, 15)]
    while todo:
        x, y = todo.pop()
        if 0 <= x < 16 and 0 <= y < 16 and (x, y) not in seen and passable(x, y):
            seen.add((x, y))
            todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return seen


def bystander_look(who, g, empty):
    """-> (the new 16x16 indexes of one look, {(x, y): letter} for what sprites draw over them: G his own green, W
    white). Donkey Kong Jr.'s outline is closed but for the end of his white shirt in one look, so the ground is what
    lies outside it; Luigi's face meets the ground at one pixel, so his ground is what matches the bare-ground look.
    Under the sprites Luigi has the hedge's green and Donkey Kong Jr. his tan; Jr.'s eyes and Luigi's cap need none
    (LINE_COLORS)."""
    line = lambda x, y: 0 <= y < 16 and g[y][x] == 3
    if who == "dkjr":
        shirt = {(x, y) for y in range(16) for x in range(16) if not g[y][x] and line(x, y - 1) and line(x, y + 1)}
        ground = outside(lambda x, y: g[y][x] != 3 and (x, y) not in shirt)
    else:
        ground = outside(lambda x, y: g[y][x] == empty[y][x])
        if line(8, 7):  # his face is black: the pixel before his brow is none of his
            ground.add((6, 4))

    white = {(x, y) for y in range(16) for x in range(16) if not g[y][x] and (x, y) not in ground}
    black = ["".join("#" if v == 3 else "." for v in row[:9]) for row in g]
    brim = next((y for y in range(16) if "#####" in black[y]), -1)
    green = set()
    if who == "luigi" and brim >= 0:
        his = {(x, y) for y in range(16) for x in range(16) if g[y][x] != 3 and (x, y) not in ground}
        green = {(x, y) for x, y in his if y <= brim or x <= 3 and y >= 12 or x >= 11 and y <= brim + 2}
        # the shirt is the large white patch below his face; the overalls' two 2 x 2 buttons and a pixel of his neck
        # are skin
        green |= {q for p in pieces(q for q in white if q[1] >= 8) if len(p) > 4 for q in p}

    out = [[0] * 16 for _ in range(16)]
    for y in range(16):
        for x in range(16):
            i = g[y][x]
            if (x, y) in ground or i == 2:
                out[y][x] = 2 if i == 2 else 1
            elif i == 3:
                out[y][x] = 3
            elif (x, y) in green:
                out[y][x] = 2

    over = dict.fromkeys(green, "G")
    eyes = white if who == "dkjr" else {(x, y) for x, y in white if brim + 2 <= y < 8 and line(8, 7)}
    over.update(dict.fromkeys(eyes - green, "W"))

    # a color the raster puts in the palette on these rows, in place of one no look of him uses there
    for rows, letter, index in LINE_COLORS[who]:
        his = {q for q, ch in over.items() if ch == letter and q[1] in rows}
        if any(out[y][x] == index and (x, y) not in over for y in rows for x in range(16)):
            raise design.DesignError("oil_m: a look of %s has two colors for index %d in rows %s" % (who, index, rows))
        for x, y in his:
            out[y][x] = index
            del over[(x, y)]

    return out, over


def bystander_images():
    """-> ({original 16 bytes: re-indexed 16 bytes}, [descriptor tables], [(who, 0 top or 1 bottom, the half's 32
    re-indexed bytes, {(x, y): letter} for the sprites over it)])"""
    rom = baseline.current.rom
    images, tables, halves = {}, [], []
    for who, (first, start) in BYSTANDERS.items():
        dsts = {0x9000 + first * 16, 0x9000 + (first + 2) * 16}
        table = bgstream.descriptors(rom, 0x01, start, dsts)
        tables.append(table)
        pairs = [(table[k][2], table[k + 1][2]) for k in range(0, len(table), 2)]
        order = tuple(sorted(dsts))
        if any((table[k][1], table[k + 1][1]) != order for k in range(0, len(table), 2)):
            raise design.DesignError("oil_m: the %s descriptors are not in top, bottom pairs" % who)
        blocks = [bystander_block(t, b) for t, b in pairs]
        bare = [g for g in blocks if not any(3 in row for row in g)]
        if not bare:
            raise design.DesignError("oil_m: no bare-ground look of %s" % who)
        for top, bottom in pairs:
            new, over = bystander_look(who, bystander_block(top, bottom), bare[0])
            for half in (0, 1):
                rows = new[half * 8 : half * 8 + 8]
                data = b"".join(bgstream.tile_data([row[k : k + 8] for row in rows]) for k in (0, 8))
                mine = {(x, y - half * 8): ch for (x, y), ch in over.items() if y // 8 == half}
                if (who, half, data, mine) not in halves:
                    halves.append((who, half, data, mine))

            for k, old in enumerate((top[:16], top[16:], bottom[:16], bottom[16:])):
                rows = new[(k // 2) * 8 : (k // 2) * 8 + 8]
                data = bgstream.tile_data([row[(k % 2) * 8 : (k % 2) * 8 + 8] for row in rows])
                if images.setdefault(old, data) != data:
                    raise design.DesignError(
                        "oil_m: one %s tile image would be re-indexed two ways in two looks" % who
                    )

    # a dump of the built ROM shows the new images: none may also be an old one that changes
    if any(images.get(new, new) != new for new in images.values()):
        raise design.DesignError("oil_m: a re-indexed bystander image is another look's original")
    return images, tables, halves


BYSTANDER_IMAGES, BYSTANDER_TABLES, BYSTANDER_HALVES = bystander_images()
# the OBJ palette and its color for each letter of a bystander's sprites
OVER = {("luigi", "G"): ("luigi", 1), ("luigi", "W"): ("splash", 1), ("dkjr", "W"): ("dkjr", 1)}
CORNERS = {"dkjr": (2, 16), "luigi": (16, 16)}


def bystander_sprites():
    """Sprites for the colors the bystanders' cells lack, each shown for the looks that have it: a byte of the half's
    tiles tells them from the others (floats.look_sprite)"""
    # the first ones get the last free OAM entries: Jr.'s shirt would turn tan, Luigi's green only the hedge's
    for who, half in (("dkjr", 1), ("luigi", 1), ("luigi", 0)):
        first, _ = BYSTANDERS[who]
        looks = [(data, mine) for w, h, data, mine in BYSTANDER_HALVES if (w, h) == (who, half)]
        shown = {}  # (letter, window, shape) -> the looks' data
        for data, mine in looks:
            for letter in sorted(set(mine.values())):
                left = {q for q, ch in mine.items() if ch == letter}
                for wx, wy in companions.cover(left):
                    inside = {(x, y) for x, y in left if wx <= x < wx + 8 and wy <= y < wy + 8}
                    left -= inside
                    color = OVER[(who, letter)][1]
                    shape = tuple(tuple(color if (wx + c, r) in inside else 0 for c in range(8)) for r in range(8))
                    shown.setdefault((letter, wx, shape), set()).add(data)

        every = {data for data, _ in looks}
        filled = lambda item: sum(v != 0 for row in item[0][2] for v in row)
        for (letter, wx, shape), wanted in sorted(shown.items(), key=filled, reverse=True):
            having, match = set(wanted), lambda k, v: {d for d in every if d[k] == v}
            while wanted:
                k, v = max(
                    ((k, d[k]) for d in sorted(wanted) for k in range(32) if match(k, d[k]) <= having),
                    key=lambda kv: (len(match(*kv) & wanted), -len(match(*kv))), default=(None, None),
                )
                if k is None:
                    raise design.DesignError(
                        "oil_m: no byte tells a look of %s from the others: half %d, %s, %d looks of %d"
                        % (who, half, letter, len(wanted), len(every))
                    )
                cx, cy = CORNERS[who]
                floats.look_sprite(
                    oil, (cx, cy + half), 0x9000 + (first + 2 * half) * 16 + k, v, OVER[(who, letter)][0], shape, dx=wx
                )
                wanted = wanted - match(k, v)


bystander_sprites()
BYSTANDER_TILES = range(0x50, 0x58)
oil.rom_changes = {romdata.off(TILESET_BANK, 0x4000): TILESET_BANK}
for table in BYSTANDER_TABLES:
    oil.rom_changes.update(bgstream.table_changes(table, BYSTANDER_IMAGES))
oil.rom_changes.update(
    bgstream.tileset_copy(
        baseline.current.rom, STATE, BYSTANDER_IMAGES, BYSTANDER_TILES,
        TILESET_BANK, TILESET_ADDRESS,
    )
)


def compile_streamed(frames):
    """the design model sees the bystanders as the patched ROM shows them"""
    frames = bgstream.patch_frames(frames, BYSTANDER_IMAGES, BYSTANDER_TILES)
    s = design.Screen.compile(oil, frames)
    # LINE_COLORS: Jr.'s eyes (lines 131-133) and the lower half of Luigi's cap (from 132) in place of the hedge's dark
    # green, the cap's top in place of his skin, which line 143 has none of
    attrs.set_step_raster(s, [
        (131, {"by_dkjr": {2: WHITE}, "by_luigi": {0: MARIO_SKIN, 2: LUIGI_GREEN}}),
        (135, {"by_dkjr": {2: LEAF}, "by_luigi": {2: LEAF}}),
        (143, {"by_luigi": {0: LUIGI_GREEN}}),
    ])
    return s


oil.compile = compile_streamed

SCREENS = [oil]
