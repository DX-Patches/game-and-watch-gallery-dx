"""Fire, Modern mode, in the style of the Modern games of Game & Watch Gallery 2 and 3: blue sky,
green hills, a red-roofed castle, a gold carriage, and every character in its own colors.

Paper regions: E sky, F the hills and forest behind the hedge, G the ground in front of it, W what
an outline encloses (castle walls, clouds, the carriage, the tree crowns).
"""

import attrs, baseline, bgredraw, companions, design, designs, floats, poses, redraw, romdata
from vivid import (
    DKJR_BROWN, DKJR_TAN, GOLD, GRASS, INK, LEAF, LUIGI_GREEN, MARIO_RED, MARIO_SKIN, OVERALLS, RED, SHOE_BROWN,
    SKY, WHITE, YOSHI_GREEN,
)

ROOF = "#ff5a31"
ROOF_DARK = "#b41808"
# the tower's shadow on the sky beside its balcony: a deeper shade of the sky's own blue
SHADE = "#2a6cd8"
BRICK = "#f0c890"
CARRIAGE_GOLD = "#e8a000"

# on the sprites: the grass is almost his green (contrast 1.36), so his body is as deep as Luigi's
YOSHI_BODY = LUIGI_GREEN
PINK = "#ff5aa4"

fire = baseline.baseline("fire_m")
# 05:4FFB draws a jumper behind the background only from X anchor $90 on (the carriage); the survey counts every jumper
# of that call site, so its pixels count from there on only, with three columns of margin for the widest pose
BEHIND_FROM = 12
fire.behind_pixels = {
    cell: mask
    for cell, mask in designs.behind_pixels(romdata.NAMES.index("fire_m"), 20).items()
    if cell[0] >= BEHIND_FROM
}
fire.bgpals, fire.rules = [], []

# the clouds, and Toad's and the Bob-omb's miss marks
fire.bg("sky", E=SKY, W=WHITE, L=WHITE, D=RED, K=INK)
# the score digits and MISS share it: their enclosed white must stay sky, so W is left out
fire.bg("flame", E=SKY, L=GOLD, D=RED, K=INK)
# D: the carriage's black front edge, which the rocking carriage (Fire's map piece 10) draws in two land cells
fire.bg("land", first="F", F=GRASS, G=GRASS, W=GRASS, L=LEAF, E=SKY, K=INK, D=INK)
# The tower's shadow (cells 3,6 3,7 3,8 4,8) needs sky, a deeper blue and black, and no slot is free: it takes the
# roof's slot, which the roof borrows at the top of the screen (bgredraw's borrow, attrs.py's raster). The roof's dark
# red stays in it as its unused dark gray, so the raster rewrites one color.
fire.bg("shadow", E=SKY, L=SHADE, D=ROOF_DARK, K=INK)
ROOF_PALETTE = design.BGPalette("roof", E=SKY, W=ROOF, L=ROOF, D=ROOF_DARK, K=INK)
# white first: the corner icon (0,17) is animated, so it must show in bank 0
fire.bg("castle", first="W", E=SKY, W=WHITE, L=BRICK, K=INK)
# the castle's two palettes keep the same order, so its edge tiles re-index alike over sky and grass
fire.bg("castle_ground", first="W", F=GRASS, G=GRASS, W=WHITE, L=BRICK, K=INK)
fire.bg("carriage", G=GRASS, F=GRASS, W=WHITE, L=CARRIAGE_GOLD, D=INK, K=INK)
# the pause bar keeps the house pause palette (white letters with gray edges on black), slot 7
fire.pause_rows = [[designs.PAUSE_PALETTE] * 32] * len(baseline.PAUSE_ROWS)

fire.paint("sky", rect=(0, 0, 19, 17))
fire.paint("flame", rect=(3, 0, 5, 3))
fire.paint("flame", rect=(11, 0, 13, 1))
fire.paint("flame", cells="15,0 16,0")
fire.paint("land", rect=(4, 8, 19, 17))
fire.paint("land", rect=(0, 15, 3, 16))
fire.paint("land", cells="6,7 7,7 10,7 11,7 12,7 13,7 15,7 16,7 17,7 18,7 19,7 18,6 19,6")
fire.paint("land", cells="1,17 2,17 3,17")
fire.paint("shadow", rect=(0, 0, 2, 2))  # the roof: it borrows the shadow's slot (below)
fire.paint("castle", rect=(0, 3, 2, 8))
fire.paint("castle", cells="0,17")
# the shapes on the sky beside the tower's balcony are its shadow
fire.paint("shadow", cells="3,6 3,7 3,8 4,8")
# the wisps trailing off the flame are smoke, white as the clouds. Their dither leaves single
# paper pixels enclosed (white in this palette): those are sky, so the tiles need no copies.
fire.paint("sky", cells="5,3")
fire.mark("E", [
    (43, 28), (45, 28), (46, 27), (47, 28), (48, 27), (49, 26), (50, 27), (51, 20), (51, 22),
    (51, 26), (59, 12), (59, 14), (59, 20), (61, 20), (62, 19), (63, 20), (64, 19), (65, 18),
    (66, 19), (67, 18), (75, 12), (75, 14),
])
# 5,8 is stamped below; as all sky it classifies without re-indexing the blank tile
fire.paint("sky", cells="5,8")
fire.paint("castle_ground", rect=(0, 9, 3, 14))
fire.paint("carriage", rect=(17, 11, 19, 14))
# blank grass, or the top of the roof when the carriage bounces up (Fire's map piece 9)
fire.paint("carriage", cells="18,10 19,10")


def classify(frame):
    """the bounced-up carriage (map piece 9) shows tile 0F at 17,12: left of its outline (x 136-137) are the trees
    behind it, whose lines the carriage palette has no leaf for, so those pixels are grass (F)"""
    sem, m = design.Screen.classify(fire, frame)
    if m[12][17] == 0x0F:
        for y in range(96, 104):
            for x in (136, 137):
                if sem[y][x] in "WL":
                    sem[y][x] = "F"
    return sem, m


fire.classify = classify


def line(points):
    """screen pixels of a polyline [(x, y), ...], 8-connected: a 4-connected fill cannot cross it"""
    out = [points[0]]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        n = max(abs(x1 - x0), abs(y1 - y0))
        out += [
            (x0 + round((x1 - x0) * k / n), y0 + round((y1 - y0) * k / n)) for k in range(1, n + 1)
        ]
    return out


def fence(s, outer, inner, points, toward=(0, -1)):
    """a paper border where the art has none: `inner` on the line, `outer` on the pixels next to it
    in the direction `toward` (default: just above)"""
    s.mark(outer, line([(x + toward[0], y + toward[1]) for x, y in points]))
    s.mark(inner, line(points))


# single seed pixels: a seeded cell would make its enclosed white paper too
fire.mark("E", [(100, 28), (60, 50), (1, 1)])
fire.mark("F", [(44, 87), (125, 66)])
fire.mark("G", [(60, 110), (20, 125)])
# The hills are open strokes. Across a blank cell their border with the sky runs on the cell's edge:
# all blank cells show one tile, and a shared tile must classify alike everywhere.
fence(fire, "E", "F", [(48, 64), (48, 71)], toward=(-1, 0))
fence(fire, "E", "F", [(22, 72), (47, 72)])
fence(fire, "E", "F", [(63, 64), (79, 64)])
fire.mark("E", [(112, 64), (112, 65), (112, 66), (112, 67), (112, 68)])
fire.mark("F", [(111, 64), (111, 66), (111, 67), (111, 68), (111, 69), (112, 69)])
fence(fire, "E", "F", [(136, 61)])
# the first hill's shoulder, drawn into its blank cell: sky above the diagonal, hill below
fire.stamp(5, 8, ["".join("0" if c + r >= 7 else "2" for c in range(8)) for r in range(8)], "land")


STATE = romdata.NAMES.index("fire_m")
FRAMES = designs.frames_for(baseline.current.rom, STATE)
plume_art = bgredraw.Art(fire)
# The plume over the tower keeps the art's own strokes, dark gray ember and light gray gold. The dithered arc at its top
# is smoke: its cells take the clouds' palette (their enclosed paper is sky).
fire.paint("sky", rect=(3, 0, 5, 0))
plume_art.look(design.BGPalette("smoke", E=SKY, L=WHITE, D=RED, K=INK), rect=(3, 0, 5, 0))

# the plume's last dither row falls on the grass at the castle's foot: three dots, grass
plume_art.region("grass", range(len(FRAMES)), pixels="25,72 28,72 31,72", of="1")
plume_art.colors(grass=GRASS)
# the roof in its own colors at the top of the screen, in the shadow's slot (see the palettes)
plume_art.borrow(ROOF_PALETTE, " ".join("%d,%d" % (x, y) for y in range(3) for x in range(3)), "shadow")

# Yoshi's miss mark opens to the right; at the screen's edge that notch would look enclosed
fire.mark("E", [(159, 20), (159, 21)])
# the castle's lower wall has no outline at its foot
fence(fire, "W", "G", [(0, 120), (11, 120)])


# Every entry of every pose gets its palette (poses.paint): tiles A0-CF hold the carriers in play
# and the miss sequence after a miss, and Mario and Luigi share tiles.
fire.objpals, fire.sprite_rules = [], []
# Toad as in Manhole: red cap with white spots and a white face over a blue vest
fire.obj("toad", " ".join((WHITE, RED, INK)))
fire.obj("vest", " ".join((WHITE, OVERALLS, INK)))
# the carriers in Gallery 2's own colors: cap, shirt and shoes, skin, and black for the outline,
# hair, mustache and overalls (their tiles are re-indexed below)
fire.obj("mario", " ".join((MARIO_RED, MARIO_SKIN, INK)))
fire.obj("luigi", " ".join((LUIGI_GREEN, MARIO_SKIN, INK)))
fire.obj("yoshi", " ".join((WHITE, YOSHI_BODY, INK)))
fire.obj("dkjr", " ".join((WHITE, DKJR_TAN, DKJR_BROWN)))
# stars, halos, the trampoline, Bob-ombs, explosions, sweat, and Peach's head: gold hair and crown and a white face
fire.obj("gold", " ".join((WHITE, GOLD, INK)))
# the colors the brothers' own palettes lack: their emblem and eyes, their shoes (their buttons are in gold)
fire.obj("brothers", " ".join((WHITE, SHOE_BROWN, INK)))
# a palette past the eight, in a slot the frame's other sprites leave free (floats.py): Peach's dress, her heart and
# Yoshi's tongue (red when no slot is free)
floats.palette(fire, "pink", " ".join((WHITE, PINK, INK)), fallback="toad")
# yoshi and gold: free in some frames, as brothers has a slot
floats.lenders(fire, ["dkjr", "vest", "yoshi", "gold"])

GROUP = 3
painter = poses.Painter(fire, GROUP)
give, cast = painter.give, painter.cast
TRAMPOLINE_TILES = {0x90}
SWEAT_TILES = {0x4B, 0xC5}  # 4B drips, C5 flies off (3:65, 69)


def carriers(frames, stacked=False):
    """-> {entry: "luigi" or "mario"}: Luigi is the taller, left figure (the upper when stacked).
    The trampoline goes gold and the sweat with it, unless a design painted the entry already."""
    side = {}
    for f in frames:
        found = poses.entries(GROUP, [f])
        if not found:
            continue
        props = [e for e in found if e.tile in TRAMPOLINE_TILES | SWEAT_TILES]
        give("gold", [e for e in props if (e.bank, e.addr) not in painter.painted])
        found = [e for e in found if e.tile not in TRAMPOLINE_TILES | SWEAT_TILES]
        axis = (lambda e: e.y) if stacked else (lambda e: e.x)
        middle = (min(map(axis, found)) + max(map(axis, found)) + 8) / 2
        for e in found:
            side[(e.bank, e.addr)] = "luigi" if axis(e) + 4 < middle else "mario"
    return side


cast("yoshi", poses.spans(113, 114))
cast("pink", [48])
cast("gold", poses.spans((70, 79), (84, 101), 104))


def masked(fig, frame, mask, table, lines=""):
    """Regions from a mask drawn over a pose, a letter per pixel ('.' where it is transparent):
    table[letter] names the class of the game's white, gray and black there. Black at the figure's
    edge stays outline, and black beside a light pixel of a letter in `lines` stays black (the
    line between a cap and a face)."""
    rows = mask.split()
    pose = fig.poses[frame]
    wrong = [
        "%d,%d" % (x, y)
        for y in range(pose.height)
        for x in range(pose.width)
        if (rows[y][x] == ".") != (pose.index[y][x] == 0)
    ]
    if wrong:
        raise design.DesignError(
            "fire_m: the mask of pose 3:%d disagrees with the art at %s" % (frame, " ".join(wrong))
        )
    found = {}
    for y in range(pose.height):
        for x in range(pose.width):
            letter, i = rows[y][x], pose.index[y][x]
            if not i:
                continue
            near = [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
            if i == 3 and any(not pose.inside(a, b) or not pose.index[b][a] for a, b in near):
                cls = "outline"
            elif i == 3 and any(
                pose.inside(a, b) and rows[b][a] in lines and pose.index[b][a] in (1, 2)
                for a, b in near
            ):
                cls = "black"
            else:
                cls = table[letter][i - 1]

            found.setdefault(cls, []).append((x, y))

    for cls, pixels in found.items():
        fig.region(cls, frame, pixels=pixels)


# Toad's art: white cap with black spots, gray face, black vest (masks: C cap, F face, B body, S his
# dizzy stars). The cap's white is red and its spots white, about half red as Gallery 2 and 3 draw
# it. Where cap and vest share a tile (3:10, 3:12) the vest stays black: three colors.
TOAD_MASKS = {
    0: """.....CCCCC...... ....CCCCCCC..... ...CCCCCCCCC.... ..CCCCCCCCCC....
          ..CCCCCCCCCC.... ..CCCCFFFFFF.... ..CCCCFFFFFFF... ...CCCFFFFFFF...
          ....FFFFFFFF.... .....BBBBBB..... ....BBBBBBBBB... ....BBBBBBBBB...
          ....BBBBBBB..... .....BBBB....... .....BBB........ ................""",
    1: """.....CCCCC...... ....CCCCCCC..... ...CCCCCCCCC.... ..CCCCCCCCCC....
          ..CCCCCCCCCC.... ..CCCCFFFFFFF... ..CCCCFFFFFFFF.. ...CCCFFFFFFF...
          ....FFFFFFFF.... ....BBBBBBBBB... ...BBBBBBBBBB... ....BBBBBBBB....
          ......BBBBB..... .......BBB...... ........BB...... ................""",
    2: """................ ......CCCCCC.... .....CCCCCCCC... ....CCCCCCCCCC..
          ....CCCCCCCCCC.. ...CCCCCCCCCCC.. ..FFFFFFFFFFFF.. ...FFFFFFFFFF...
          ...FFFFFFFFF.... ...BBBBBBBBB.... ..BBBBBBBBBBB... ..BBBBBBBBBB....
          ..BBBBBBBBB..... ...BB..BBB...... ................ ................""",
    3: """................ ................ .........CCCC... .....B..CCCCCC..
          ....BBBBCCCCCCC. ....BBBBCCCCCCCC ...BBBBBCCCCCCCC ..BBBBBFFFCCCCCC
          .BBBBBFFFFFCCCCC .BBBBBFFFFFCCCCC ...BBBFFFFFCCCC. ....BBFFFFCCCC..
          .....BB.FFF..... .........F...... ................ ................""",
    4: """................ ................ ...BBB...CC..... ..BBBBBFFCC.....
          ..BBBBFFFFCCC... ...BBBFFFFCCCC.. ...BBBFFFCCCCCC. ..BBBBFFFCCCCCC.
          ..BBBBFFFFCCCCC. ..BBBFFFFFCCCCC. ...BBFFFFFCCCCC. ....BFFFFCCCCCC.
          .....B..CCCCCC.. .........CCCC... ................ ................""",
    10: """................ ......CCCC...... .....CCCCCC..... ....CCCCCCCC....
           ...CCCCCCCCCC... ...CCCFFFFFFF... ...FFFFFFFFFF... ...FFFFFFFFFFF..
           ....BBBBBBBBB... ....BBBBBBBBBBB. .....BBBBBBBBBB. .......BBBBBBB..
           ........BBBBB... ................ ................ ................""",
    11: """..SS....CCCCC... ..SSS..CCCCCCC.. ...SS.CCCCCCCCC. .....CCCCCCCCCC.
           .SSS.CCCCCCCCCC. SSS..CCCCCFFFFF. .S...CCCCCFFFFFF ......CCCCFFFFFF
           .......FFFFFFFF. ........BBBBBBB. .......BBBBBBB.. .......BBBBBBB..
           ........BBBBB... ........BBBBB... ..........BB.... ................""",
    12: """................ ........CCCCC... .......CCCCCCC.. ......CCCCCCCCC.
           .....CCCCCCCCCC. .....CCCCCCCCCC. .....CCCCCFFFFF. .....CCCCCFFFFFF
           ......CCFFFFFFFF .......FFFFFFFF. ........BBBBBB.. .......BBBBBBBB.
           .......BBBBBBBB. .......BBBBBBB.. .......BB....... ................""",
}
TOAD_PARTS = {
    "C": ("spots", "spots", "cap"),
    "F": ("face", "face", "black"),
    "B": ("face", "face", "vest"),
    "S": ("face", "face", "black"),
}
toad = redraw.Figure(fire, GROUP, poses.spans((0, 12)))
for f, mask in TOAD_MASKS.items():
    masked(toad, f, mask, TOAD_PARTS, lines="F")
TOAD_COLORS = dict(outline=INK, black=INK, cap=WHITE, spots=RED, face=WHITE, vest=OVERALLS)
redraw.recolor(fire, toad, TOAD_COLORS, ["toad", "vest"])

# Peach's art draws hair, face and gloves white, crown and skirt gray, bodice black (C crown, H hair, F face, D bodice
# and gloves, S skirt); the head is in the gold palette, the dress in pink
PEACH_MASKS = {
    49: """......CC.C.CC... ......CCCCCCC... ......CCCCCCC... .....HHHHHHHHH..
           ....HHHHHFFHHHH. ...HHHHHFFFFHHHH ..HHHHHFFFFFFHH. ...HHHHFFFFFFF..
           ...HHHHFFFFFF... ..HHHHHFFFFDDDD. ..HHHHHDDDDDDDDD .HHHHHHDDDDDDDD.
           ..HHHHHHDDDDDDD. ...HHHHHDDDDDD.. ..HHHHDDDDDDDD.. ....HHHHDDDDDD..
           ...SSSSSSSSSSSS. ..SSSSSSSSSSSSS. ..SSSSSSSSSSSSSS .SSSSSSSSSSSSSSS
           .SSSSSSSSSSSSSSS ..SSSSSSSSSSSSSS ...SSSSSSSSSSSS. .....SSSSSSSS...""",
    50: """.....C.................. ...CCCC................. ...CCCCHHHH.............
           .CCCCHHHHHH............. .CCCHHHHHHHH............ ..HHHHHFFFF.............
           .HHHHHFFFFFF............ .HHHHHFFFFFFF........... .HHHHHFFFFFFF..DDD......
           .HHHHHFFFFFF.DDDDDD..... .HHHHHHDDDDDDDDDDD...... ..HHHHHDDDDDDDDD........
           ..HHHHHHDDDDDD.......... .HHHHHHHDDDDD........... ..HHHHDDDDDDDD..........
           ..HHHDDDDDDDDD.......... ...SSSSSSSSSSSS......... ..SSSSSSSSSSSSS.........
           ..SSSSSSSSSSSSSS........ .SSSSSSSSSSSSSSS........ .SSSSSSSSSSSSSSS........
           ..SSSSSSSSSSSSSS........ ...SSSSSSSSSSSS......... .....SSSSSSSS...........""",
}
PEACH_PARTS = {
    "C": ("gold", "gold", "black"),
    "H": ("gold", "gold", "black"),
    "F": ("face", "face", "black"),
    "D": ("face", "face", "pink"),
    "S": ("face", "pink", "pink"),
}
peach = redraw.Figure(fire, GROUP, [49, 50])
for f, mask in PEACH_MASKS.items():
    masked(peach, f, mask, PEACH_PARTS)
PEACH_COLORS = dict(outline=INK, black=INK, gold=GOLD, face=WHITE, pink=PINK)
redraw.recolor(fire, peach, PEACH_COLORS, ["gold", "pink"])


# Donkey Kong Jr.: dark brown fur and outline, a tan face and limbs, white eyes and chest (the art's own
# order of shades, so every tile keeps its indexes and stays in bank 0)
dkjr = redraw.Figure(fire, GROUP, poses.spans((13, 17), (26, 28)), outline=False)
DKJR_COLORS = dict(black=DKJR_BROWN, gray=DKJR_TAN, white=WHITE)
redraw.recolor(fire, dkjr, DKJR_COLORS, ["dkjr"])

# Yoshi and his angel: green where the art is gray and black where it is black, with red shoes and saddle, as in
# Manhole. His shoes are the white sole behind him and the black shapes with a shine, his saddle the black shape with
# a white dot on his back: red inside, black at the edges. The angel's black halo turns gold.
YOSHI_RED = {
    29: "3,11 4,11 3,12 4,12 3,13 4,13 5,8 5,9 6,9 5,10 11,11 11,12 12,12 10,13 11,13 9,14 10,14",
    33: "1,12 2,12 1,13 2,13 3,13 2,14 3,14 4,10 9,13 10,13",
    34: "1,1 2,1 1,2 2,2 3,2 1,3 2,3 3,3 2,4 3,4 10,1 11,1 11,2 10,3 11,3 10,4 11,4 10,5",
    43: "4,17 4,18 4,22 6,22 9,22 10,22 11,22",
}
yoshi = redraw.Figure(fire, GROUP, poses.spans((29, 47), 51))
for f, pixels in YOSHI_RED.items():
    yoshi.region("red", f, pixels=pixels)
for f in (43, 45):
    yoshi.region("halo", f, rect=(0, 0, 16, 7))
YOSHI_COLORS = dict(
    outline=INK, black=INK, gray=YOSHI_BODY, white=WHITE, halo=GOLD, red=MARIO_RED
)
YOSHI_CLASSES = yoshi.tile_classes()
redraw.keep_in_bank_0(fire, (toad, peach, dkjr))

# Yoshi's egg: the art draws a gray middle and four gray lobes along the outline in a white net.
# The lobes are the spots and the middle (the largest gray patch) is white: a white egg with four
# green spots, not a green gem.
egg = redraw.Figure(fire, GROUP, poses.spans((105, 112)))
for frame, pose in egg.poses.items():
    patches, seen = [], set()
    for y0 in range(pose.height):
        for x0 in range(pose.width):
            if pose.index[y0][x0] != 2 or (x0, y0) in seen:
                continue
            patches.append(redraw.flood(pose, [(x0, y0)], (2,)))
            seen |= patches[-1]
    egg.region("white", frame, pixels=max(patches, key=len), of="gray")
redraw.recolor(
    fire, egg, dict(outline=INK, black=INK, white=WHITE, gray=YOSHI_BODY), ["yoshi"]
)
redraw.keep_in_bank_0(fire, (egg,))

# Every carrier pose with its own data (3:21, 22 and 52-63 repeat 3:20 and 3:64). 3:20 and 23 are
# drawn while A0-CF hold the miss sequence's art (the build gives those entries tile numbers of
# their own, sprites.bank1_tiles).
CARRIER_POSES = [18, 19, 20, 23, 24, 25, 64, 65, 66, 67, 68, 69, 80, 83]
# The caps the brothers lose in 3:80 draw the trampoline's tile, in their own colors. The shine on Mario's is his
# palette's skin: a white one would need a companion, and the fullest frames have no OAM entry left for it.
caps = [e for e in poses.entries(GROUP, [80]) if e.tile in TRAMPOLINE_TILES]
give("yoshi", [e for e in caps if e.x < 16])
give("mario", [e for e in caps if e.x >= 16])
mario_cap = redraw.Figure(fire, GROUP, [80], keep=lambda e: e.tile in TRAMPOLINE_TILES and e.x >= 16)
CAP_COLORS = {1: MARIO_SKIN, 2: MARIO_RED, 3: INK}
side = carriers([f for f in CARRIER_POSES if f not in (20, 23)])
side.update(carriers([20, 23], stacked=True))
# the middle of 3:65 falls inside Luigi's back foot
side.update({(e.bank, e.addr): "luigi" for e in poses.entries(GROUP, [65]) if e.tile == 0xB6})
figures = {
    who: redraw.Figure(
        fire, GROUP, CARRIER_POSES, skip=TRAMPOLINE_TILES | SWEAT_TILES,
        keep=lambda e, who=who: side[(e.bank, e.addr)] == who,
    )
    for who in ("luigi", "mario")
}
luigi_fig, mario_fig = figures["luigi"], figures["mario"]
# Boxes in pose coordinates, inclusive; a fifth item overrides the classes a box takes (CLASSES). Cap and shoes take the
# gray and white inside them; the torso's gray and white is shirt, its black the straps and folds; the rest is skin. The
# mirrored and repeated poses (3:21, 22, 24, 25, 52-63) show the same tiles.
REGIONS = {
    "luigi": {
        18: {"cap": [(8, 0, 18, 2)], "shoes": [(2, 17, 9, 23), (14, 17, 22, 23)],
             "torso": [(8, 10, 19, 14)]},
        # standing: white sleeves, black overalls bib, the gray hands held in front of it
        19: {"cap": [(0, 0, 10, 2)], "shoes": [(2, 18, 12, 23)],
             "torso": [(1, 10, 9, 10)], "shirt": [(1, 11, 9, 15, "white")]},
        20: {"cap": [(2, 1, 9, 4)]},
        23: {"cap": [(2, 0, 9, 3)]},
        64: {"cap": [(0, 0, 11, 3)], "shoes": [(8, 19, 14, 23), (16, 14, 21, 19)],
             "torso": [(2, 11, 15, 14), (10, 10, 10, 10)]},
        65: {"cap": [(0, 0, 11, 4)], "shoes": [(8, 20, 14, 23), (16, 15, 22, 20)],
             "torso": [(1, 12, 14, 15), (10, 11, 10, 11)]},
        # the raised arm: a sleeve below the hand on the trampoline
        66: {"cap": [(3, 0, 11, 2)], "shoes": [(2, 19, 13, 23)],
             "torso": [(4, 10, 11, 13), (11, 9, 14, 12)]},
        67: {"cap": [(0, 0, 8, 3)], "shoes": [(1, 19, 13, 23)],
             "torso": [(3, 11, 11, 13), (8, 10, 9, 10), (10, 9, 14, 12)]},
        68: {"cap": [(5, 0, 16, 2)], "shoes": [(0, 17, 16, 23)], "torso": [(5, 8, 12, 12)]},
        69: {"cap": [(5, 0, 16, 2)], "shoes": [(7, 19, 15, 23)], "torso": [(5, 8, 12, 12)]},
        80: {"cap": [(3, 1, 11, 4, "black gray")], "shoes": [(0, 18, 14, 23)],
             "shirt": [(1, 7, 1, 9, "gray"), (13, 7, 13, 9, "gray")]},
        # after a miss: shoulders, white sleeves and a black bib with light buttons
        83: {"cap": [(2, 0, 12, 2)], "shoes": [(3, 19, 13, 23)], "torso": [(1, 10, 11, 11)],
             "shirt": [(1, 12, 13, 14, "white")], "hands": [(6, 13, 10, 14)]},
    },
    "mario": {
        18: {"cap": [(10, 4, 15, 6)], "shoes": [(7, 19, 12, 21), (18, 18, 22, 23)],
             "torso": [(9, 14, 20, 18)]},
        19: {"cap": [(3, 4, 8, 6)], "shoes": [(1, 19, 11, 21)],
             "torso": [(1, 14, 9, 14)], "shirt": [(1, 15, 9, 18, "white")]},
        # stacked: the top rows are Luigi's nose and mustache (skin and black need no green); the
        # cap is solid red below them
        20: {"cap": [(2, 3, 10, 5, "gray white black")]},
        23: {"cap": [(2, 2, 10, 4, "gray white black")]},
        64: {"cap": [(9, 1, 16, 6)], "shoes": [(4, 18, 11, 23), (12, 15, 19, 21)],
             "torso": [(4, 11, 13, 14)]},
        65: {"cap": [(9, 1, 16, 6)], "shoes": [(4, 18, 11, 23), (12, 15, 20, 21)],
             "torso": [(3, 11, 13, 14)]},
        66: {"cap": [(6, 3, 11, 6)], "shoes": [(1, 19, 13, 23)], "torso": [(3, 11, 12, 14)]},
        67: {"cap": [(9, 3, 15, 5)], "shoes": [(1, 19, 14, 23)],
             "torso": [(3, 11, 15, 14)]},
        # turning: the gray piece at his left is read as an arm (skin), the gray at his right as
        # his other hand
        68: {"cap": [(17, 2, 24, 7)], "shoes": [(9, 20, 15, 23)],
             "torso": [(10, 12, 15, 15), (16, 12, 22, 15)]},
        69: {"cap": [(17, 3, 24, 8)], "shoes": [(9, 20, 15, 23)],
             "torso": [(10, 13, 15, 16), (16, 12, 22, 16)]},
        # a front view: the cap's dark top and its light band, the arms up beside the face
        80: {"cap": [(5, 4, 11, 5, "black gray")], "shoes": [(1, 15, 15, 20)],
             "shirt": [(2, 9, 3, 11, "gray"), (13, 9, 14, 11, "gray"), (3, 6, 3, 7, "gray"),
                       (13, 6, 13, 7, "gray")]},
        # his right arm (the white beside the torso) is a sleeve, as Luigi's is
        83: {"cap": [(6, 4, 12, 6)], "shoes": [(2, 20, 13, 23)],
             "torso": [(3, 14, 12, 16), (12, 13, 12, 13)]},
    },
}
CLASSES = {"cap": "gray white black", "shoes": "gray white", "shirt": "black",
           "torso": "gray white", "hands": "shirt"}
for who, by_pose in REGIONS.items():
    for f, parts in by_pose.items():
        for cls in ("cap", "shoes", "shirt", "torso", "hands"):
            for x0, y0, x1, y1, *of in parts.get(cls, []):
                figures[who].region(
                    {"torso": "shirt"}.get(cls, cls), f, rect=(x0, y0, x1, y1),
                    of=of[0] if of else CLASSES[cls],
                )
# Per pose: in the head box white stays white and gray is skin but for the cap strip; the buttons are gold, the torso's
# other white the shirt's color; set: single pixels by letter (K black, C cap, S skin, U shirt, W white, Y button, B
# shoe). capfill: a front crown's black that is cap; shoes_brown: shoes the game draws white.
PAINTED = {
    ("luigi", 18): dict(head=(8, 0, 18, 9), cap="9,2 9,3 10,3 9,4 10,4 9,5 9,6",
                        buttons="12,13 13,13 12,14 13,14 16,13 16,14", set={"U": "20,13"}),
    ("luigi", 19): dict(head=(0, 0, 10, 9), cap="1,2 1,3 2,3 1,4 2,4 1,5 1,6", buttons="7,11"),
    ("luigi", 20): dict(head=(0, 0, 15, 7), cap="3,2 4,2 5,2 6,2 6,3 7,3 8,3 7,4 8,4 8,5 9,5"),
    ("luigi", 23): dict(head=(0, 0, 15, 7), cap="3,1 4,1 5,1 6,1 6,2 7,2 8,2 7,3 8,3 8,4 9,4"),
    ("luigi", 64): dict(head=(1, 1, 15, 9), cap="3,2 2,3 2,4 3,4 2,5 3,5 2,6 2,7", buttons="6,12"),
    ("luigi", 65): dict(head=(0, 2, 15, 10), cap="2,3 1,4 1,5 2,5 1,6 2,6 1,7 1,8", buttons="6,14",
                        set={"B": "17,14 15,17 15,18", "W": "16,14"}),
    ("luigi", 66): dict(head=(2, 0, 15, 9), cap="5,1 9,1 4,2 10,2", buttons="10,14 7,15 8,15"),
    ("luigi", 67): dict(head=(0, 0, 15, 9), cap="6,1 7,2 7,3", buttons="9,14 10,14 6,15 7,15",
                        set={"U": "12,13"}),
    ("luigi", 68): dict(head=(5, 0, 19, 8), cap="13,1 14,2 13,3 14,3 13,4 14,4 14,5",
                        buttons="6,13 7,13 6,14 7,14 10,13 11,13 10,14 11,14", set={"U": "14,11 15,11"}),
    ("luigi", 69): dict(head=(5, 0, 18, 8), cap="13,1 14,2 13,3 14,3 13,4 14,4",
                        buttons="7,13 8,13 7,14 8,14 11,13 12,13 11,14 12,14",
                        set={"U": "14,11 15,11 16,11 15,12", "W": "2,15",
                             "B": "1,15 1,16 2,16 1,17 2,17 3,17 2,18 3,18 3,19 4,19"}),
    # 3:80, the jump: their caps fly off, so the cap's black on their heads is brown hair, and the gray row
    # above the eyes skin
    ("luigi", 80): dict(head=(0, 0, 14, 9),
                        buttons="5,14 6,14 5,15 6,15 8,14 9,14 8,15 9,15",
                        set={"U": "2,10 3,10 2,11 3,11 3,12 4,12 3,13 11,10 12,10 11,11 12,11 10,12 11,12 11,13",
                             "B": "5,2 6,2 7,2 8,2 9,2 4,3 5,3 6,3 7,3 8,3 9,3 10,3 4,4 10,4"},
                        shoes_brown=True),
    ("luigi", 83): dict(head=(0, 0, 13, 9), cap="3,2 3,3 4,3 3,4 4,4 3,5 3,6",
                        buttons="6,13 7,13 9,13 10,13 6,14 7,14 9,14 10,14"),
    ("mario", 18): dict(head=(9, 3, 19, 13), cap="10,6 10,7 11,7 10,8 11,8 10,9 10,10",
                        buttons="13,17 14,17 13,18 14,18 17,17 17,18", set={"B": "10,18 11,18"}),
    ("mario", 19): dict(head=(1, 3, 12, 13), cap="3,6 3,7 4,7 2,8 3,8 2,9 2,10", buttons="8,15"),
    ("mario", 20): dict(head=(0, 0, 15, 12), cap="6,3 7,3 8,3 9,3 3,4 4,4 9,4 10,4 10,5",
                        set={"U": "11,13 10,14 11,14 12,14"}),
    ("mario", 23): dict(head=(0, 0, 15, 11), cap="5,2 6,2 7,2 8,2 3,3 8,3 9,3 9,4 9,5 10,5",
                        set={"U": "10,12 11,12 9,13 10,13 11,13"}),
    ("mario", 64): dict(head=(7, 3, 15, 11), cap="13,5 14,6 14,7 13,7 14,8 13,8 14,9 14,10",
                        buttons="8,16 9,16", set={"W": "0,7"}),
    ("mario", 65): dict(head=(7, 3, 14, 11), cap="13,6 13,7 12,7 13,8 12,8 13,9 13,10", buttons="7,16 8,16"),
    ("mario", 66): dict(head=(6, 2, 13, 10), cap="6,3 7,3 8,3 8,4 9,4 9,5 10,5 10,6 11,6",
                        buttons="6,16 7,16", set={"W": "0,7"}),
    ("mario", 67): dict(head=(6, 2, 15, 10), cap="13,4 14,5 14,6 13,6 14,7 13,7 14,8 14,9", buttons="6,16 7,16"),
    ("mario", 68): dict(head=(14, 4, 23, 12), cap="21,6 22,7 22,8 21,8 22,9 21,9 22,10 22,11",
                        set={"W": "8,15", "B": "7,15 7,16 8,16 7,17 8,17 9,17 8,18 9,18 8,19 9,19"}),
    ("mario", 69): dict(head=(14, 5, 23, 12), cap="21,7 22,8 22,9 21,9 22,10 21,10 22,11 22,12",
                        set={"W": "8,7 8,13", "B": "7,13 7,14 8,14 7,15 8,15 7,16 8,16 7,17 8,17"}),
    ("mario", 80): dict(head=(2, 2, 14, 9),
                        buttons="6,14 7,14 9,14 10,14 6,15 7,15 9,15 10,15",
                        set={"U": "4,11 3,12 4,12 5,12 3,13 4,13 5,13 4,14 "
                                  "12,11 11,12 12,12 13,12 11,13 12,13 13,13 12,14",
                             "B": "5,4 6,4 7,4 8,4 9,4 10,4 11,4"},
                        shoes_brown=True),
    ("mario", 83): dict(head=(2, 3, 13, 12), cap="11,6 10,7 11,7 10,8 11,8 11,9 11,10",
                        buttons="4,17 5,17 4,18 5,18 8,17 9,17 8,18 9,18"),
}
points = lambda text: [tuple(int(v) for v in p.split(",")) for p in text.split()]


# The game shades the brothers' white sleeves with gray along their lower edge, which would show as a strip of skin
# under each: these gray pixels are the shirt's color, as no slot is free for a lighter shade of it.
SLEEVE_SHADES = {
    ("luigi", 64): "11,12 9,13 10,13",
    ("luigi", 65): "12,12 9,14 10,14",
    ("luigi", 66): "10,12 11,12 6,13 7,13 8,13 9,13",
    ("luigi", 67): "7,10 7,12 8,12 9,12 10,12 5,13 6,13 7,13",
    ("luigi", 68): "10,10 11,10 7,11 8,11 9,11 16,11 17,11 15,12 16,12",
    ("luigi", 69): "7,11 11,11 17,11 8,12 9,12 10,12 16,12 17,12 15,13 16,13",
    ("mario", 64): "5,13 6,14",
    ("mario", 65): "6,14",
    ("mario", 66): "5,14 8,14",
    ("mario", 67): "4,13 6,14",
    ("mario", 68): "11,14 12,15",
    ("mario", 69): "11,15 12,16",
}


def painted_pose(fig, classes, who, f, pose):
    """-> rows of labels (K C S U W Y B, "." clear) for one pose"""
    spec = PAINTED[(who, f)]
    x0, y0, x1, y1 = spec["head"]
    out = [["."] * pose.width for _ in range(pose.height)]
    for y in range(pose.height):
        for x in range(pose.width):
            i = pose.index[y][x]
            if not i:
                continue
            n, r, c = pose.source[y][x]
            cls = classes[fig.key(pose.entries[n])][r][c]
            if i == 3:
                out[y][x] = "K"
            elif x0 <= x <= x1 and y0 <= y <= y1:
                out[y][x] = "W" if i == 1 else "S"
            elif cls == "shoes":
                out[y][x] = "B" if i == 2 or spec.get("shoes_brown") else "W"
            elif i == 1:
                out[y][x] = "U" if cls == "shirt" else "?"
            else:
                out[y][x] = "S"

    for key, want, shade in (("cap", "C", 2), ("capfill", "C", 3), ("buttons", "Y", 1)):
        for x, y in points(spec.get(key, "")):
            if pose.index[y][x] != shade:
                raise design.DesignError("fire_m: %s 3:%d %d,%d is not the shade its %s needs" % (who, f, x, y, key))
            out[y][x] = want

    for lab, text in spec.get("set", {}).items():
        for x, y in points(text):
            out[y][x] = lab
    for x, y in points(SLEEVE_SHADES.get((who, f), "")):
        if out[y][x] != "S" or pose.index[y][x] != 2:
            raise design.DesignError(
                "fire_m: %s 3:%d sleeve shade %d,%d is %s, not gray skin" % (who, f, x, y, out[y][x])
            )
        out[y][x] = "U"
    left = [(x, y) for y in range(pose.height) for x in range(pose.width) if out[y][x] == "?"]
    if left:
        raise design.DesignError("fire_m: %s 3:%d: white pixels outside head, torso and shoes %s" % (who, f, left))
    return out


PAINTING = {}  # (who, tile key, row, column) -> label
for who, fig in figures.items():
    classes = fig.tile_classes()
    for f, pose in fig.poses.items():
        if (who, f) not in PAINTED:
            continue
        labels = painted_pose(fig, classes, who, f, pose)
        for y in range(pose.height):
            for x in range(pose.width):
                if pose.source[y][x]:
                    n, r, c = pose.source[y][x]
                    k = (who, fig.key(pose.entries[n]), r, c)
                    if PAINTING.setdefault(k, labels[y][x]) != labels[y][x]:
                        raise design.DesignError("fire_m: %s tile %s %d,%d is %s in one pose and %s in 3:%d"
                                                 % (who, redraw.label(k[1]), c, r, PAINTING[k], labels[y][x], f))
# the mirrored poses (3:24, 25) show 18's and 19's tiles: every pixel any pose shows has its label
for who, fig in figures.items():
    for f, pose in fig.poses.items():
        for y in range(pose.height):
            for x in range(pose.width):
                if pose.source[y][x]:
                    n, r, c = pose.source[y][x]
                    if (who, fig.key(pose.entries[n]), r, c) not in PAINTING:
                        raise design.DesignError("fire_m: %s 3:%d %d,%d has no color" % (who, f, x, y))
# at the left and right spots a see-through pixel is shut in between Luigi's cap and forehead: skin, as in Oil Panic
# (3:18 and 19 keep theirs open)
AS_DRAWN = {}
for f, (x, y) in ((64, (8, 3)), (65, (7, 4)), (68, (8, 2)), (69, (8, 2))):
    pose = luigi_fig.poses[f]
    e, r, c = next(
        (e, y - ey, 7 - (x - ex) if luigi_fig.rom.u8(e.bank, e.addr + 3) & 0x20 else x - ex)
        for e, (ex, ey) in zip(pose.entries, pose.at) if 0 <= x - ex < 8 and 0 <= y - ey < 8
    )
    drawn = luigi_fig.pixels[luigi_fig.key(e)]
    AS_DRAWN[luigi_fig.key(e)] = drawn
    filled = [list(row) for row in drawn]
    assert filled[r][c] == 0
    filled[r][c] = 2
    luigi_fig.pixels[luigi_fig.key(e)] = filled
    PAINTING[("luigi", luigi_fig.key(e), r, c)] = "S"
# Mario's raised shoe (3:68, 69) reaches one pixel past its own tile, whose first column is empty: that sprite sits a
# pixel further right and draws the whole shoe, so its brown needs no companion on Luigi's buttons' lines
RAISED_SHOES = {68: (0x64, "8,15"), 69: (0x9A, "8,13 8,14 8,15 8,16 8,17")}
raised = []  # (the shoe's entry, {(row, column): label} it takes over)
for f, (tile, text) in RAISED_SHOES.items():
    pose = mario_fig.poses[f]
    e, (ex, ey) = next((e, at) for e, at in zip(pose.entries, pose.at) if e.tile == tile)
    over = {}
    for x, y in points(text):
        n, r, c = pose.source[y][x]
        over[(y - ey, x - ex - 1)] = PAINTING[("mario", mario_fig.key(pose.entries[n]), r, c)]
        PAINTING[("mario", mario_fig.key(pose.entries[n]), r, c)] = None
    raised.append((e, over))
PAINT_COLORS = {"K": INK, "S": MARIO_SKIN, "W": WHITE, "Y": GOLD, "B": SHOE_BROWN}


def painted_color(who, key, r, c):
    if who == "mario_cap":
        return CAP_COLORS.get(mario_cap.pixels[key][r][c])
    if who == "yoshi":
        return YOSHI_COLORS.get(YOSHI_CLASSES[key][r][c])
    label = PAINTING.get((who, key, r, c))
    if label is None:
        return None
    return {"luigi": LUIGI_GREEN, "mario": MARIO_RED}[who] if label in "CU" else PAINT_COLORS[label]


BASES = {"luigi": ["luigi", "brothers", "gold", "yoshi"], "mario": ["mario", "brothers", "gold"]}
# for one frame of each jump the game draws them carrying and jumping at once (3:67, then 3:80), and each needs its
# companions: the jump's brown hair is clear in its own sprites
BASES["mario_cap"] = ["mario"]
# Yoshi's red is Mario's, whose palette the carriers always hold
BASES["yoshi"] = ["yoshi", "gold"]
companions.paint(
    fire, GROUP, dict(figures, mario_cap=mario_cap, yoshi=yoshi), painted_color, BASES,
    ["brothers", "gold", "yoshi", "mario"], most=4,
    last=poses.spans((29, 47), 51),
    # where the brothers and Yoshi meet on a line: the places that lost the fewest pixels in 65,000 frames of play
    rows={(18, 0): 0, (18, 1): 0, (18, 4): 2, (29, 0): 1, (33, 0): 3, (33, 1): 7, (64, 0): 4, (66, 0): 3, (67, 0): 3,
          (67, 1): 0, (80, 1): 1, (80, 2): 5},
    alone={(68, 0): 4, (69, 1): 4, (69, 2): 4},  # the brothers' buttons, high or low in their tile
    over=(80,), under=poses.spans((18, 25), (52, 69)),
)
luigi_fig.pixels.update(AS_DRAWN)
redraw.keep_in_bank_0(fire, (*figures.values(), yoshi))
for e, over in raised:
    px = fire.entry_pixels.get((e.bank, e.addr)) or mario_fig.pixels[mario_fig.key(e)]
    assert not any(row[0] for row in px)
    colors = [WHITE, SHOE_BROWN, INK]  # brothers
    redraw.nudge(fire, e, 1, 0, [
        [colors.index(PAINT_COLORS[over[(r, c)]]) + 1 if (r, c) in over else (row + [0])[c + 1] for c in range(8)]
        for r, row in enumerate(px)
    ])

# 3:81 and 82 were never seen drawn (so the version of A0-CF they show is not known): plain
# palettes
unseen = carriers([81, 82])
for e in poses.entries(GROUP, [81, 82]):
    if (e.bank, e.addr) in unseen:
        give(unseen[(e.bank, e.addr)], [e])

# 3:102 and 103: the small Toads who run from the carriage when it burns (Game B). Their caps are
# drawn the other way round from the big Toad's, black with white spots: the black is the red.
SMALL_TOAD_MASKS = {
    102: """................ ................ ...CCCCCC....SS. ..CCCCCCCC..SS.S
            .CCCCCCCCCC...S. .CCCCCCCCCC..... .CCCCCCCCCC.SS.. .CCCFFFFCCC.S.S.
            ..FFFFFFFFF..SS. ..FFFFFFFF...... ...BBBBBB....... ...BBBBBBB......
            ..BBBBBBB....... .BBBBBBBBB...... ..BBBBBBBBB..... ...BB...BBB.....""",
    103: """................ ................ ....CCCCCC...... ...CCCCCCCC.....
            ..CCCCCCCCCC.... ..CCCCCCCCCC.... ..CCCCCCCCCC.... ..CCCFFFFCCC....
            ...FFFFFFFFF.... ...FFFFFFFF..... ....BBBBBB...... ...BBBBBBBB.....
            ...BBBBBBBB..... ....BBBBBB...... ...BBBBBBB...... ...BBBBBBB......""",
}
small_toad = redraw.Figure(fire, GROUP, [102, 103])
for f, mask in SMALL_TOAD_MASKS.items():
    masked(small_toad, f, mask, dict(TOAD_PARTS, C=("cap", "spots", "spots")), lines="F")
redraw.recolor(fire, small_toad, TOAD_COLORS, ["toad", "vest"])


# A miss mark is the head of whoever fell, drawn into cells 18, 16 and 14 of rows 1-2 (the
# engine gives each head its palette as the game draws it: attrs.py). Donkey Kong Jr. and Yoshi
# borrow the slots of the carriage and the castle on the grass, which show only in rows 9-14.
marks = attrs.Marks(fire, group=3, cells=(14, 1, 19, 2), misses=0xC115)
marks.head(
    "Toad", (0xF4, 0xF5, 0xF6, 0xF7),
    palette="sky",
    letters=dict(s=SKY, r=RED, w=WHITE, k=INK),
    paint=[
        "ssssskkkkkksssss",
        "ssskkrrrrrrkksss",
        "sskwwwwwwwrrrkss",
        "skrwwwwwwwrrrrks",
        "skrwwwwwwwrrrrks",
        "krrwwwwwwwrrrwwk",
        "krrwwwwwwwrrwwwk",
        "krrrrrrrrrrrwwwk",
        "krrrrrrrrrrrwwwk",
        "krrkkkkkkkrrrrrk",
        "krkwwkwwkwkkrrrk",
        "krkwkkwwkkwkkrks",
        "skkwwkwwkwwkrrks",
        "skkwwwwwwwwkrkss",
        "sskkwwrrwwkkksss",
        "sssskkkkkkksssss",
    ],
)
# Donkey Kong Jr.'s brown head takes the slot just below Yoshi's, so that the raster writes both as one run
# (attrs.event_pieces), and each head keeps the colors its slot's own palette has at the same index: the raster's
# routine stays within its 255 bytes.
marks.head(
    "Donkey Kong Jr.", (0xF0, 0xF1, 0xF2, 0xF3),
    colors=[WHITE, SKY, DKJR_TAN, DKJR_BROWN],
    borrow="castle_ground",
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
    "Yoshi", (0xF8, 0xF9, 0xFA, 0xFB),
    colors=[SKY, YOSHI_GREEN, WHITE, INK],
    borrow="carriage",
    letters=dict(s=SKY, w=WHITE, g=YOSHI_GREEN, k=INK),
    paint=[
        "ssssssssssssssss",
        "ssssssssssssssss",
        "sskkkskkssssssss",
        "skkggkggksssssss",
        "skgwwkwkkkkkksss",
        "skgwkgkkgggggkss",
        "skgkkgkggkkgkgks",
        "skkwwkggggkgkggk",
        "skkgkkgggggggggk",
        "skgggggggggggggk",
        "kggggggggggggggk",
        "kggwwkgggggggggk",
        "kgwwwwkgggggggks",
        "skwwwwkgggggkkks",
        "sskwwkkkggkkkgwk",
        "ssskkkkkkkkkkkkk",
    ],
    over=dict(palette="pink", letters=dict(p=PINK), paint=[
        # his tongue, in the mouth under his snout: no BG palette here has pink
        *["." * 16] * 14,
        ".............pp.",
        "." * 16,
    ]),
)
# the fourth (tiles 80-83, never seen drawn) is a Bob-omb: white eyes, his feet red and white
marks.head(
    "Bob-omb", (0x80, 0x81, 0x82, 0x83),
    palette="sky",
    letters=dict(s=SKY, r=RED, w=WHITE, k=INK),
    paint=[
        "ssssssssssssssss",
        "sskkrkkkksssssss",
        "skwwkkkkkkksssss",
        "kwrkkkkkkkkkssss",
        "kwkkkkkkwkwkksss",
        "rkkkkkkkkwkwksss",
        "kkkkkkkkkwkwkkss",
        "kkkkkkkkkkkkkkss",
        "kkkkkkkkkkkkkkks",
        "kkkkkkkkkkkkkwwk",
        "skwwkkkkkkkkkwrk",
        "krrwwkkkkkkkwrrk",
        "krrrwkkkkkkkwrks",
        "krrrwkkkkkkwrkss",
        "skrrkkkkksskksss",
        "sskkksssssssssss",
    ],
    over=dict(palette="gold", letters=dict(o=GOLD), paint=[
        # his feet gold, as his sprite's (3:98-99): no BG palette here has white, gold and black
        *["." * 16] * 10,
        "..............o.",
        ".oo..........oo.",
        ".ooo.........o..",
        ".ooo........o...",
        "..oo............",
        "." * 16,
    ]),
)
# cells whose run-time tiles (score digits, GAME OVER) the survey never showed: they must stay in
# bank 0, because the game rewrites those tiles in bank 0 only
BANK0_ONLY = [(x, y) for x in (11, 12, 13) for y in (0, 1)] + [
    (x, 9) for x in (5, 6, 7, 8, 11, 12, 13, 14)
]


def compile_with_hud(frames):
    s = plume_art.compile(frames)
    wrong = [cell for cell in BANK0_ONLY if s.attr[cell[1]][cell[0]] & 8]
    if wrong:
        raise design.DesignError(
            "fire_m: cells %s must stay in bank 0 (the game rewrites their tiles)"
            % " ".join("%d,%d" % c for c in wrong)
        )
    return s


fire.compile = marks.compile(compile_with_hud)

# The corner icon (cell 0,17): the game redraws tile EF there (two looks), so a sprite of that tile shows it over the
# cell. The cell never shows another tile, so the sprite goes by the state (C0A7) and needs no HBlank to read the map.
floats.cell_sprite(fire, (0, 17), 0xEF, "mario", watch=(0xC0A7, STATE))
# The squashed carriage (map piece 10) shows tile 23 at 16,12, a land cell with no white: the left of its front panel
# is a sprite in toad's white, which no floating palette borrows
FRONT_PANEL = [(7, 1), (7, 2), (6, 3), (7, 3), (6, 4), (7, 4), (6, 5), (7, 5)]  # cell column, row
# it waits for the rocking's steps 2 and 6 (C271, 05:57B1), which change in the frame the piece is queued; the map
# changes a frame later, so a sprite waiting for the map came a frame late and stayed a frame too long
for step in (2, 6):
    floats.cell_sprite(fire, (16, 12), step, "toad", watch=0xC271,
                       shape=[[int((c, r) in FRONT_PANEL) for c in range(8)] for r in range(8)])
# GAME OVER (group 14's pieces 16 and 17): its cells take the pause bar's slot, which nothing shows
# while the game is over, in the grass's colors, so the letters' box blends into the hills
for at, tile in ((0x9925, 0x30), (0x992B, 0x34)):
    floats.queue_attr(
        fire, at, tile, 4, designs.PAUSE_PALETTE, [GRASS, GRASS, LEAF, INK], gate=(0xC115, 3)
    )

SCREENS = [fire]
