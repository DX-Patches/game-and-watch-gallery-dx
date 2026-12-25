"""Gallery Corner's museum pages and the ending in the vivid colors of Game & Watch Gallery 2
and 3. Gallery Corner itself and the night castle only get their off-palette colors swapped."""

import baseline, bgredraw, companions, design, designs, floats, pal, poses, redraw, romdata
from vivid import (
    BLUE, BROWN, CYAN, DEEP_GREEN, DKJR_BROWN, DKJR_TAN, GOLD, GREEN, INK, LCD, LCD_DARK, LCD_MID, LUIGI_GREEN,
    MARIO_RED, MARIO_SKIN, NAVY, ORANGE, OVERALLS, PINK, RED, SHOE_BROWN, SKIN, WHITE, YELLOW,
)

STATE_BYTE = 0xC0A7  # the game's state number: a cell sprite watching it shows all through a state

PAGES = (
    "ball parachute judge fire_attack flag_man octopus manhole mario_bros vermin chef helmet "
    "cement_factory fire turtle_bridge lion boxing"
).split()

# pixel rows where the wallpaper's dither runs into the name plate and the text box
WALL_BITS = (0, 1, 22, 23, 96, 97, 98, 140, 141, 142, 143)
# the insides of the round joints there: at the name plate's top corners and the text box's, white like the plate's
# lower ones
JOINTS = (
    "3,1 4,1 5,1 2,2 3,2 2,3 2,4 154,1 155,1 156,1 156,2 157,2 157,3 157,4 "
    "5,98 6,98 5,99 6,99 153,98 154,98 153,99 154,99"
)
# frame, picture and wallpaper cells: most pages, Mario Bros. (a wide picture), Boxing (a wide
# short one)
LAYOUTS = {
    "page_mario_bros": ((1, 3, 18, 11), (2, 4, 17, 10), []),
    "page_boxing": ((0, 4, 19, 10), (1, 5, 18, 9), [(1, 3, 18, 3), (1, 11, 18, 11)]),
}
STANDARD = ((4, 3, 15, 11), (5, 4, 14, 10), [(1, 3, 3, 11), (16, 3, 18, 11)])


def page(name):
    """Blue wall with cyan diamonds, a white name plate and text box, a gold frame around the
    LCD picture."""
    frame, picture, walls = LAYOUTS.get(name, STANDARD)
    s = baseline.baseline(name)

    # one palette for every border cell: the dither bits of the wall share cells with the borders
    s.bg("trim", slot=0, E=BLUE, D=BLUE, L=CYAN, W=WHITE, K=INK)
    s.bg("paper", slot=1, E=WHITE, K=INK)
    s.bg("frame", slot=2, E=BLUE, W=YELLOW, L=YELLOW, D=ORANGE, K=INK)
    s.bg("lcd", slot=3, F=LCD, L=LCD_MID, D=LCD_DARK, K=INK)
    s.rules = []
    s.paint("trim", rect=(0, 0, 19, 17))
    s.paint("paper", rect=(1, 1, 18, 1))
    s.paint("paper", rect=(1, 13, 18, 16))
    s.paint("frame", rect=frame)
    s.paint("lcd", rect=picture)
    for wall in walls:
        s.paper(rect=wall, region="E")
    s.paper(rect=picture, region="F")
    # a checker dither has no connected paper, so these are marked pixel by pixel
    for x in range(160):
        s.mark("E", [(x, y) for y in WALL_BITS])
    s.mark("E", [(x, y) for y in range(144) for x in (0, 1, 2, 157, 158, 159)])
    s.mark("W", JOINTS)

    # the old games' figures are sprites that only use black
    s.objpals = []
    s.sprite_rules = []
    s.obj("figure", " ".join((LCD, LCD, INK)))
    s.sprite("figure", range(256))
    return s


# cells that show the blank tile above the horizon: pure sky
SKY_BLANKS = (
    "0,3 1,3 2,3 6,3 10,3 11,3 12,3 13,3 14,3 15,3 19,3 6,4 7,4 8,4 9,4 10,4 13,4 14,4 15,4 16,4 "
    "17,4 18,4 19,4 6,5 7,5 8,5 9,5 10,5 11,5 12,5 7,6 8,6 12,6 1,7 2,7 3,7 4,7 7,7 8,7 9,7 10,7 "
    "11,7 12,7 13,8 7,8 8,8 9,8 6,8 0,9 4,9 9,9 0,10 5,10 9,10 13,10"
)
# The ending's own sprites are group 18: poses 10-18 hold Luigi (left) and Mario (right) with a
# pole between them, poses 0-9 the star and its sparkle. The pole's tiles: its middle, and its
# ends with a hand and a sleeve of either brother.
POLE_TILES = {0x09, 0x0B, 0x0E, 0x51, 0x54}
POLE_ENDS = {"luigi": {0x0A, 0x0D, 0x50, 0x53}, "mario": {0x0C, 0x0F, 0x52, 0x55}}
BAR_TILES = POLE_TILES | POLE_ENDS["luigi"] | POLE_ENDS["mario"]
POLE_ROWS = range(17, 25)  # the rows of a pose the pole lies in
FIGURE_POSES = poses.spans((10, 18))
# Walking (pose 11), Mario's back heel is a tile of its own left of his cap; in pose 10 tile 22
# holds Luigi's toe and Mario's heel, so its palette has both shoe colors.
HEEL_TILE = 0x27
SHARED_FEET_TILE = 0x22
MARIO_HEEL = "23,26 22,27 23,27 22,28 23,28 23,29"  # in tile 22, pose 10


def paint_figures(s):
    """Gives the entries of poses 10-18 to Luigi or Mario by their place in the pose and returns
    the tiles of each. Their palettes are companions.paint's choice: a shoe tile of only brown, white
    and black takes the feet palette and needs no companion, on lines 132-135, the brothers' busiest."""
    who, tiles = {}, {"luigi": set(), "mario": set()}
    for frame in FIGURE_POSES:
        found = poses.entries(18, [frame])
        split = next(e.x for e in found if e.tile == 0x08) - 8  # Mario's cap starts the right side
        for e in found:
            if e.tile not in BAR_TILES:
                name = "luigi" if e.x < split and e.tile != HEEL_TILE else "mario"
                if who.setdefault((e.bank, e.addr), name) != name:
                    raise SystemExit("ending: entry %02X:%04X is two figures" % (e.bank, e.addr))
                tiles[name].add(e.tile)

    if tiles["luigi"] & tiles["mario"]:
        raise SystemExit("ending: Luigi and Mario share tiles")
    entries = [e for f in FIGURE_POSES for e in poses.entries(18, [f])]
    poses.paint(s, "feet", [e for e in entries if e.tile == SHARED_FEET_TILE])
    return tiles


# rows of each brother's own pose (cap, the head down to the chin) in the carrying poses and in
# pose 15, where they wave
BROTHER_ROWS = {
    "luigi": {"carry": (3, 14), "wave": (2, 15)},
    "mario": {"carry": (10, 19), "wave": (9, 16)},
}


# Pose 15, cheering, faces us: the white on the black bib is the raised arm's sleeve, a little shirt
# at the collar and the other shoulder, and two 2 x 2 buttons, which Gallery 2's Mario draws light.
CHEER_BUTTONS = {
    "luigi": "14,18 15,18 14,19 15,19 18,18 19,18 18,19 19,19",
    "mario": "3,23 4,23 3,24 4,24 7,23 8,23 7,24 8,24",
}
CHEER_TEETH = {"luigi": "", "mario": "5,18 6,18"}  # Mario's open mouth is below his mustache row
# By tile pixel (tile, row, column): the caps reach lower than their rows, in the cheer (Luigi's 40, Mario's 2E 2F) and
# the carry (07, 19), and a white speck by Mario's collar is black (4C, and 0C 0F 3C where the plank bends and in the
# walk)
BROTHER_PAINT = {
    "luigi": {(0x40, 3, 4): "own", (0x40, 4, 3): "own", (0x07, 4, 3): "own"},
    "mario": {
        (0x2E, 0, 7): "own", (0x2F, 2, 2): "own", (0x2F, 3, 2): "own", (0x2F, 3, 3): "own", (0x2F, 4, 3): "own",
        (0x2F, 4, 4): "own", (0x19, 3, 1): "own", (0x19, 3, 2): "own", (0x19, 4, 2): "own", (0x19, 4, 3): "own",
        (0x4C, 3, 2): "K", (0x0C, 3, 2): "K", (0x0F, 3, 2): "K", (0x3C, 3, 2): "K",
    },
}


def plank_pixels(s):
    """-> tile pixels (tile, row, column) of the plank the brothers carry: the white and gray of the pole's middle
    tiles and what of them joins it in the pole's rows, up to the black before each brother's hand"""
    out = set()
    for pose in redraw.Figure(s, 18, [p for p in FIGURE_POSES if p != 15]).poses.values():
        middle = [(x, y) for y in POLE_ROWS for x in range(pose.width) if pose.source[y][x]
                  and pose.entries[pose.source[y][x][0]].tile in POLE_TILES]
        for x, y in redraw.flood(pose, middle, rows=POLE_ROWS):
            n, r, c = pose.source[y][x]
            out.add((pose.entries[n].tile, r, c))
    return out


def brothers(s, tiles):
    """Mario and Luigi as in Fire: cap and shirt in their color, the cap's white emblem and the eyes white, shoes brown
    with white highlights, buttons gold; outline, hair, mustache and overalls black; face and hands skin. The plank
    they carry is white, as Fire's stretcher: its ends share tiles with their hands and sleeves. What a tile's
    palette lacks goes on companion sprites (companions.py)."""
    plank = plank_pixels(s)
    figs = {}
    for name in ("luigi", "mario"):
        twin = "mario" if name == "luigi" else "luigi"
        other = tiles[twin] | POLE_ENDS[twin] | (POLE_TILES if name == "mario" else set())
        fig = redraw.Figure(s, 18, FIGURE_POSES, skip=other)
        for f, pose in fig.poses.items():
            cap, chin = BROTHER_ROWS[name]["wave" if f == 15 else "carry"]
            w, h = pose.width - 1, pose.height - 1
            ox = min(e.x for e in pose.entries)  # the pose's left edge in the frame's coordinates
            fig.region("cap", f, rect=(0, 0, w, cap), of="black gray white")
            fig.region("skin", f, rect=(0, cap + 1, w, chin), of="gray white")
            if f != 15:  # he waves in pose 15, with no pole
                fig.region("skin", f, rect=(13 - ox, 17, 27 - ox, 24), of="white")
            shoes = 26 if f in (10, 11) else 28  # they walk in poses 10 and 11
            fig.region("shirt", f, rect=(0, chin + 1, w, 27), of="white")
            fig.region("skin", f, rect=(0, chin + 1, w, shoes - 1), of="gray")
            fig.region("shirt", f, rect=(0, shoes, w, h), of="gray white")
            if f == 15:
                fig.region("skin", f, pixels=CHEER_BUTTONS[name] + " " + CHEER_TEETH[name])
            if f == 10 and name == "luigi":
                fig.region("heel", f, pixels=MARIO_HEEL, of="shirt")
            fig.region("black", f, rect=(0, 0, w, h), of="outline")

        figs[name] = fig

    painting = {}
    for name, fig in figs.items():
        classes = fig.tile_classes()
        for f, pose in fig.poses.items():
            cap, chin = BROTHER_ROWS[name]["wave" if f == 15 else "carry"]
            shoes = 26 if f in (10, 11) else 28
            buttons = {tuple(int(v) for v in p.split(",")) for p in CHEER_BUTTONS[name].split()} if f == 15 else set()
            for y in range(pose.height):
                for x in range(pose.width):
                    if not pose.source[y][x]:
                        continue
                    n, r, c = pose.source[y][x]
                    key = fig.key(pose.entries[n])
                    i = pose.index[y][x]
                    if (x, y) in buttons:
                        label = "Y"
                    elif y <= cap:
                        label = {1: "W", 2: "own", 3: "K"}[i]
                    elif y <= chin and i == 1:
                        label = "W"
                    elif y >= shoes and i in (1, 2):
                        label = "B" if i == 2 else "W"
                    else:
                        label = {
                            "cap": "own", "shirt": "own", "skin": "S", "black": "K", "heel": "B",
                        }[classes[key][r][c]]

                    label = BROTHER_PAINT[name].get((key[0], r, c), label)
                    if (key[0], r, c) in plank:
                        label = "W"
                    k = (name, key, r, c)
                    if painting.setdefault(k, label) != label:
                        raise design.DesignError("ending: %s tile %s %d,%d is %s in one pose and %s in %d"
                                                 % (name, redraw.label(key), c, r, painting[k], label, f))

    look = {"K": INK, "S": MARIO_SKIN, "W": WHITE, "Y": GOLD, "B": SHOE_BROWN}
    own = {"luigi": LUIGI_GREEN, "mario": MARIO_RED}

    def color_at(name, key, r, c):
        label = painting.get((name, key, r, c))
        return None if label is None else own[name] if label == "own" else look[label]

    # The grass Toads' pants sprites (painted_sprites) take lines 124-131, rows 20-27 here, and the star bounces
    # down to 128-135, so a crowded line there drops the pants: the plank's companions get windows of their own,
    # which placement keeps above those rows.
    held = {row: 2 if row < 24 else 4 for row in range(20, 28)}
    companions.paint(s, 18, figs, color_at, {n: [n, "feet"] for n in figs}, ["brothers", "feet"], held=held,
                     apart=plank)
    return figs


def ending_design():
    """Blue sky, white clouds, green hills and grass, an orange castle; each friend in his colors."""
    s = baseline.baseline("ending")

    # The sky needs only cyan and white, so it shares the hills' palette: eight are all there are.
    s.bg("sky", slot=0, E=CYAN, F=GREEN, W=WHITE, L=GREEN, D=DEEP_GREEN, K=WHITE)
    s.bg("field", slot=1, F=GREEN, W=WHITE, L=DEEP_GREEN, D=INK, K=INK)
    s.bg("castle", slot=2, E=CYAN, W=ORANGE, L=ORANGE, D=BROWN, K=INK)
    s.bg("window", slot=3, W=WHITE, G=RED, L=ORANGE, D=INK, K=INK)
    s.bg("toad", slot=4, F=GREEN, W=WHITE, L=RED, D=INK, K=INK)
    s.bg("peach", slot=5, E=CYAN, G=SKIN, W=YELLOW, L=YELLOW, D=INK, K=INK)
    s.bg("dress", slot=6, E=CYAN, G=SKIN, W=PINK, L=PINK, D=INK, K=INK)
    s.bg("dk", slot=7, E=CYAN, W=WHITE, L=DKJR_TAN, D=CYAN, K=DKJR_BROWN)
    s.rules = []
    s.paint("sky", rect=(0, 0, 19, 17))
    s.paint("field", rect=(0, 12, 13, 12))
    s.paint("field", rect=(0, 13, 12, 17))
    s.paint("field", rect=(13, 17, 19, 17))
    s.paint("dk", rect=(0, 4, 2, 6))
    s.paint("castle", rect=(16, 5, 19, 16))
    s.paint("castle", rect=(14, 9, 15, 16))
    s.paint("castle", rect=(13, 13, 13, 16))
    s.paint("peach", rect=(13, 5, 15, 7))
    s.paint("castle", cells="15,5")
    s.paint("dress", cells="14,7 14,8 15,8")
    s.paint("toad", rect=(0, 14, 3, 15))
    s.paint("window", rect=(15, 10, 16, 12))

    s.paper(rect=(0, 0, 19, 2), region="E")
    s.paper(cells=SKY_BLANKS, region="E")

    # field paper starts at the horizon's pixel row 88 (the hills are solid above it)
    s.paper(rect=(0, 13, 12, 13), region="F")
    s.paper(rect=(4, 14, 12, 16), region="F")
    s.mark("F", [(x, y) for y in range(88, 104) for x in range(112)])
    s.mark("F", [(x, y) for y in range(136, 144) for x in range(160)])

    # the gap between the Toads, and the sky beside the small cloud on the left hill
    s.mark("F", [(x, y) for y in range(104, 136) for x in (0, 15, 16, 31)])
    s.mark("E", [(x, 87) for x in range(24, 40)])
    s.mark("E", [(x, y) for y in range(80, 88) for x in range(36, 40)])

    # the big cloud has no outline under the figures' feet, so its white starts at row 7
    s.mark("W", [(x, y) for y in range(56, 64) for x in range(8, 40)])
    s.mark("W", [(104, 104), (111, 104)])

    s.objpals = []
    s.sprite_rules = []
    s.obj("luigi", " ".join((LUIGI_GREEN, MARIO_SKIN, INK)))
    s.obj("mario", " ".join((MARIO_RED, MARIO_SKIN, INK)))
    s.obj("gold", " ".join((YELLOW, ORANGE, INK)))

    # the tile both brothers' feet share, and the colors their own palettes lack (companions.py)
    s.obj("feet", " ".join((SHOE_BROWN, WHITE, INK)))
    s.obj("brothers", " ".join((WHITE, GOLD, SHOE_BROWN)))
    s.sprite("gold", range(256))
    brothers(s, paint_figures(s))
    s.art = ending_art(s)
    s.compile = s.art.compile
    painted_sprites(s)

    return s


def indexed(frame, rect, of):
    """screen pixels of a recorded frame in rect (x0, y0, x1, y1 inclusive) whose original color index is in `of`"""
    m = frame.bgmap()
    of = {int(v) for v in of.split()}
    return [(x, y) for y in range(rect[1], rect[3] + 1) for x in range(rect[0], rect[2] + 1)
            if frame.tile(m[y // 8][x // 8])[y % 8][x % 8] in of]


def over(s, palette, color, pixels, corner, cell=None, frame=None):
    """a cell sprite in color `color` (1-3) of OBJ palette `palette` at these screen pixels, its window's top left
    at screen pixel `corner`. It shows while `cell` shows the tile it shows in recorded frame `frame`, or with no
    cell all through the ending: its record watches the game's state byte, a read that needs no HBlank."""
    if isinstance(pixels, str):
        pixels = [tuple(int(v) for v in p.split(",")) for p in pixels.split()]
    shape = [[0] * 8 for _ in range(8)]
    for x, y in pixels:
        if not (0 <= x - corner[0] < 8 and 0 <= y - corner[1] < 8):
            raise design.DesignError("ending: pixel %d,%d is outside the sprite at %d,%d" % ((x, y) + corner))
        shape[y - corner[1]][x - corner[0]] = color
    if cell is None:
        cell = (corner[0] // 8, corner[1] // 8)
        floats.cell_sprite(s, cell, romdata.NAMES.index("ending"), palette, shape=shape,
                           dx=corner[0] % 8, dy=corner[1] % 8, watch=STATE_BYTE)
    else:
        floats.cell_sprite(s, cell, frame.bgmap()[cell[1]][cell[0]], palette, shape=shape,
                           dx=corner[0] - 8 * cell[0], dy=corner[1] - 8 * cell[1])


def painted_sprites(s):
    """The colors that the cells under them lack, on sprites over ending_art's, which show if one is dropped. They take
    the OAM's last entries, so where a line passes 10 sprites (the brothers hold up to 9 on lines 124-135 while the
    Toads cheer) it drops one of these, placed to have no pixels there."""
    frames = designs.frames_for(baseline.current.rom, romdata.NAMES.index("ending"))
    floats.cell_sprites_last(s)

    # the Toads change pose every 6 to 12 frames; going by the map alone, each change showed a frame of mismatch
    floats.cell_sprites_queued(s)
    s.obj("pink", " ".join((PINK, SKIN, BROWN)))
    s.obj("blue", " ".join((OVERALLS, WHITE, INK)))

    # grass Toads (x0 their left edge): a sprite over the pants on lines 124-131, and the cheering pose's
    # cuffs on lines 130-137, recorded first so that they take the last entries and drop first
    for x0 in (0, 16):
        cell = (x0 // 8, 16)
        cheer, stand = frames[12], frames[9]
        over(s, "blue", 1, [(x0 + 2, 130), (x0 + 3, 130)], (x0 + 2, 130), cell, cheer)
        over(s, "blue", 1, indexed(cheer, (x0 + 5, 128, x0 + 12, 131), "0 1"), (x0 + 5, 124), cell, cheer)
        over(s, "blue", 1, indexed(stand, (x0 + 5, 128, x0 + 10, 131), "0 1"), (x0 + 5, 124), cell, stand)

    # the window Toad's pants in his three phases (in the first, his hands are beside them)
    for f, rect in ((0, (125, 97, 129, 100)), (2, (125, 97, 130, 100)), (4, (125, 97, 130, 100))):
        over(s, "blue", 1, indexed(frames[f], rect, "0 1"), (125, 97), (15, 12), frames[f])

    # Peach (her cells never change but for her waving arm, which doesn't reach these pixels): her eyes, the merlon's
    # brown beside her hair, her dress up under her hair, her hand on the tower's edge, her hem
    first = frames[0]
    over(s, "blue", 2, PEACH_EYES, (115, 49))
    over(s, "pink", 3, "126,49 127,49 127,53", (120, 49))
    over(s, "pink", 1, indexed(first, (120, 57, 124, 63), "0 1") + [(125, 60)], (120, 56))
    over(s, "pink", 2, indexed(first, (128, 63, 133, 65), "0 1") + [(130, 66)], (128, 63))
    over(s, "pink", 1, indexed(first, (119, 72, 122, 76), "1"), (119, 72))


# cells of the sky palette that show the sky and its clouds (the rest of it are hills and Yoshi)
SKY_CELLS = [
    (x, y)
    for y in range(9)
    for x in range(20)
    if not (y >= 5 and x >= 13 or 3 <= y <= 6 and x <= 6 or y == 8 and 10 <= x <= 12)
]
ALL = list(range(13))
PEACH_EYES = "115,51 117,51 118,53"


def ending_art(s):
    """The background figures in their own colors (bgredraw.py): Peach, the three Toads, Yoshi and
    Donkey Kong Jr."""
    art = bgredraw.Art(s)
    clouds = design.BGPalette("clouds", E=CYAN, W=WHITE, L=WHITE, D=WHITE, K=WHITE)
    art.look(clouds, cells=SKY_CELLS)

    # Peach (her arm waves in frames 11-12): gold crown, white eyes, her dress up under her hair, her hand on the
    # tower's edge
    peach = design.BGPalette("peach", E=CYAN, W=YELLOW, L=YELLOW, D=INK, K=INK)
    art.look(peach, rect=(13, 5, 15, 8))
    art.region("gold", ALL, rect=(113, 40, 122, 44), of="1 2")
    art.region("hair", ALL, rect=(108, 45, 127, 66), of="1 W")
    art.region("skin", ALL, rect=(113, 49, 122, 55), of="W")
    art.region("skin", ALL, rect=(104, 54, 113, 63), of="1 W")
    art.region("skin", ALL, rect=(125, 61, 127, 63), of="1 W")
    art.region("dress", ALL, rect=(113, 56, 119, 63), of="1 W")
    art.region("dress", ALL, rect=(113, 64, 127, 71), of="1 W")

    # her eyes' white is on sprites (painted_sprites), over skin
    art.region("skin", ALL, pixels="114,54 118,56 " + PEACH_EYES)
    art.region("dress", ALL, pixels="112,60")

    # waving (frames 11-12): hair over her raised hand's top, two black lines by her fingers
    art.region("hair", [11, 12], pixels="111,54")
    art.region("line", [11, 12], pixels="112,56 112,57")

    # the hem's last two pixels sit in the tower's cell
    art.region("hem", ALL, pixels="128,70 128,71", of="1")
    # Cells 15,5 (crown tip, hair, shaded merlon) and 16,7 (hair over the merlon) would need five
    # colors: they borrow the grass Toads' slot above their rows (attrs.py raster), the crown's sky
    # corners black. Black keeps the slot's own index, so the raster rewrites three colors.
    crown = design.BGPalette("crown", first="W", E=INK, L=YELLOW, W=ORANGE, D=BROWN, K=INK)
    art.borrow(crown, "15,5 16,7", "toad")
    art.region("gold", ALL, pixels="121,44 123,47", of="1 W")

    # the merlon's lit edge beside her crown reaches into the hair's rows
    art.region("merlon", ALL, pixels="123,45", of="W")
    art.region("merlon", ALL, rect=(128, 56, 135, 63), of="1")
    art.region("hair", ALL, pixels="128,58 128,59 129,59")
    art.colors(gold=YELLOW, hair=YELLOW, skin=SKIN, dress=PINK, merlon=ORANGE)
    art.colors(hem=INK, line=INK)

    # Toad as the Game Boy draws him, every line kept: his cap's field and spots swap to red and
    # white, the gray of his face, hands and pants is white, and his vest is the art's own black.
    toad_cap = dict(cap=RED, spot=WHITE)

    # the Toad in the tower window, three phases (frames 0-1, 2-3, 4-12); a fill from his cap's top spot finds the whole
    # cap, down the sides past the brim. Around him, and between his feet, the window is the tower's orange.
    window = design.BGPalette("window", W=WHITE, L=ORANGE, D=INK, K=INK)
    art.look(window, rect=(15, 10, 16, 12))
    for f, seed in ((0, (127, 86)), (2, (126, 84)), (4, (126, 84))):
        art.region("face", f, rect=(120, 86, 133, 95), of="1")
        art.fill("cap", f, seed, (120, 80, 135, 95), through="0 1", of="0")
        art.fill("spot", f, seed, (120, 80, 135, 95), through="0 1", of="1")
        art.region("pants", f, rect=(120, 96, 133, 103), of="1")
        # the opening above him with its shading, and beside his arms, where the dark gray stays black
        art.fill("opening", f, (121, 80), (120, 80, 135, 103))
        for corner in ((120, 92), (120, 100), (135, 92)):
            art.fill("opening", f, corner, (120, 80, 135, 103), through="0 1")

    art.region("opening", [0, 2, 4], pixels="127,102 128,102 127,103", of="0")
    art.region("opening", 4, pixels="127,103")
    art.colors(opening=ORANGE, face=WHITE, pants=WHITE, **toad_cap)

    # the Toads on the grass (the left one cheers from frame 10, the right one from 12)
    art.look(design.BGPalette("toad", F=GREEN, W=WHITE, L=RED, D=INK, K=INK), rect=(0, 14, 3, 15))
    feet = design.BGPalette("feet", F=GREEN, W=WHITE, L=DEEP_GREEN, D=INK, K=INK)
    art.look(feet, rect=(0, 16, 3, 16))
    for f in (2, 10, 12):
        for x0 in (0, 16):
            art.region("face", f, rect=(x0 + 3, 121, x0 + 12, 127), of="1")
            art.fill("cap", f, (x0 + 7, 117), (x0, 113, x0 + 15, 124), through="0 1", of="0")
            art.fill("spot", f, (x0 + 7, 117), (x0, 113, x0 + 15, 124), through="0 1", of="1")
            art.region("pants", f, rect=(x0 + 4, 128, x0 + 11, 132), of="1")
            # the white specks at his shoes' tips
            art.region("toe", f, pixels="%d,132 %d,132" % (x0 + 3, x0 + 12))

    art.colors(face=WHITE, pants=WHITE, toe=WHITE, **toad_cap)

    # Yoshi on the cloud, with his own black outline, saddle and boots as the art draws them: a
    # palette of his own in the window's slot, whose own cells lie lower down
    yoshi = design.BGPalette("yoshi", E=CYAN, W=WHITE, L=GREEN, D=WHITE, K=INK)
    cells = " ".join("%d,%d" % (x, y) for y in range(3, 7) for x in range(3, 7))
    art.borrow(yoshi, cells, "window")

    # Donkey Kong Jr.: tan face, chest and limbs, white eyes, dark brown fur and outline. His cells hold
    # sky, white, tan and brown. The white the outlines enclose is tan inside his body (the collar,
    # his shoulder) and white in his eyes; the cloud beside and between his feet stays white.
    art.look(design.BGPalette("dk", E=CYAN, W=WHITE, L=DKJR_TAN, D=WHITE, K=DKJR_BROWN), rect=(0, 4, 2, 6))
    art.region("dk_skin", ALL, rect=(3, 42, 22, 54), of="W")
    art.region("dk_eye", ALL, rect=(3, 32, 22, 41), of="W")
    art.colors(dk_skin=DKJR_TAN, dk_eye=WHITE)
    return art


# The credits (state 15), group 15. The art draws the brothers alike; Luigi is left of the cart,
# as in the ending just before.
CART_TILES = set(range(0x06, 0x1A)) | {0x1D, 0x1E, 0x1F}
POT_TILES = set(range(0x06, 0x0A)) | set(range(0x10, 0x1A))  # as it rests, squashes and stretches
POT_SHINE = "#fff7a5"
PEACH_TILES = (0x6D, 0x6E, 0x7D, 0x7E)
CREDIT_POSES = [2, 3, 4, 8, 9, 10, 11, 24, 28]
# Per pose (pose coordinates): the areas where white is the cap's shine, then those where gray is skin. Elsewhere gray
# is his cap, shirt and shoes, and white his hands and buttons. Poses 9 and 10 reuse pose 8's tiles.
CREDIT_PARTS = {
    "luigi": {
        2: ([(0, 0, 21, 4)], [(0, 5, 21, 11)]),
        3: ([(0, 0, 15, 4)], [(0, 5, 15, 11)]),
        4: ([(0, 0, 21, 5)], [(0, 6, 21, 11)]),
        8: ([(2, 3, 7, 5)], [(0, 7, 8, 9)]),
        11: ([(3, 2, 6, 4)], [(7, 3, 11, 5), (6, 6, 9, 7), (4, 8, 10, 10)]),
        24: ([(0, 0, 15, 4)], [(0, 5, 15, 10), (6, 11, 8, 11)]),
        28: ([(0, 0, 15, 4)], [(4, 5, 15, 11)]),
    },
    "mario": {
        2: ([(0, 0, 18, 6)], [(0, 7, 18, 11), (6, 12, 8, 12)]),
        3: ([(0, 0, 15, 7)], [(0, 8, 15, 13)]),
        4: ([(0, 0, 15, 7)], [(0, 8, 15, 12), (9, 13, 11, 13)]),
        8: ([(7, 4, 11, 6)], [(6, 8, 12, 9)]),
        11: ([(7, 5, 12, 6), (10, 7, 10, 7)], [(3, 7, 9, 12), (10, 11, 11, 12), (7, 13, 8, 13)]),
        24: ([(0, 0, 17, 8)], [(0, 9, 17, 13), (7, 14, 11, 14)]),
        28: ([(0, 0, 15, 8)], [(0, 9, 15, 14)]),
    },
}
# Facing us with his hands over his ears (pose 11), the art draws the cap between them black.
CAP_DRAWN_BLACK = {"luigi": (7, 2, 9, 3), "mario": (5, 4, 8, 6)}


def credits_brothers(s):
    """Mario and Luigi in Gallery 2's colors (redraw.py): cap, shirt and shoes red or green; face
    and hands skin; outline, hair and overalls black."""
    figs = {}
    mid = {}
    for f in CREDIT_POSES:
        cart = [e for e in poses.entries(15, [f]) if e.tile in CART_TILES]
        mid[f] = (min(e.x for e in cart) + max(e.x for e in cart) + 8) / 2
    for name, color in (("luigi", LUIGI_GREEN), ("mario", MARIO_RED)):
        left = name == "luigi"
        fig = redraw.Figure(
            s,
            15,
            CREDIT_POSES,
            keep=lambda e: e.tile not in CART_TILES and (e.x < mid[e.frame]) == left,
        )
        for f, (caps, skins) in CREDIT_PARTS[name].items():
            for cap in caps:
                fig.region("color", f, rect=cap, of="white")
            for skin in skins:
                fig.region("skin", f, rect=skin, of="gray")

        fig.region("color", 11, rect=CAP_DRAWN_BLACK[name], of="black")
        redraw.recolor(
            s,
            fig,
            dict(
                color=color, gray=color, skin=MARIO_SKIN, white=MARIO_SKIN, outline=NAVY, black=NAVY
            ),
            [name],
        )
        figs[name] = fig

    return figs


def credits_design():
    """The night castle, with Mario, Luigi and Peach in their own colors. The cart is tan wood with a gold pot, whose
    shine is a pale gold."""
    s = retint("castle_link", NIGHT)

    # Peach's face and arm are the window showing through her sprite, so the lit window is her
    # skin. A pixel of the white trim shares the window's top cell.
    s.bg("window", slot=4, W=SKIN, L=YELLOW, D=CYAN, K=INK)
    s.bg("window_top", slot=5, first="W", W=SKIN, E=WHITE, L=YELLOW, K=INK)
    s.paint("window", cells="0,3 0,4 0,5 1,4 1,5 1,6")
    s.paint("window_top", cells="1,3")
    s.mark("E", "14,24")
    s.objpals = []
    s.sprite_rules = []
    s.obj("gold", " ".join((WHITE, YELLOW, INK)))
    s.obj("cart", " ".join((MARIO_SKIN, YELLOW, INK)))
    s.obj("pot", " ".join((POT_SHINE, YELLOW, INK)))
    s.obj("peach", " ".join((YELLOW, PINK, INK)))
    s.obj("luigi", " ".join((LUIGI_GREEN, MARIO_SKIN, NAVY)))
    s.obj("mario", " ".join((MARIO_RED, MARIO_SKIN, NAVY)))
    s.sprite("gold", range(256))
    s.sprite("cart", CART_TILES - POT_TILES, 0)
    s.sprite("pot", POT_TILES, 0)
    s.sprite("peach", PEACH_TILES, 1)

    # the pot's last row is the cart tiles' first, where the shine's lowest pixel can only be the pot's gold; where one
    # pose holds both, the pot's right side sits a pixel lower and draws that row
    foot = redraw.Figure(s, 15, range(2, 8), keep=lambda e: e.tile == 0x0B)
    for f in range(2, 8):
        foot.region("gray", f, rect=(0, 0, 7, 0), of="white")
    redraw.recolor(s, foot, dict(outline=INK, black=INK, gray=YELLOW, white=MARIO_SKIN), ["cart"])
    whole = redraw.Figure(s, 15, (2, 3, 4), keep=lambda e: e.tile in (0x07, 0x09, 0x0B))
    s.own_tiles = set()
    for pose in whole.poses.values():
        rim, body, cart = (next(e for e in pose.entries if e.tile == t) for t in (0x07, 0x09, 0x0B))
        rows = [whole.pixels[whole.key(e)] for e in (rim, body, cart)]
        assert not any(rows[0][0])
        redraw.nudge(s, rim, 0, 1, rows[0][1:] + rows[1][:1])
        redraw.nudge(s, body, 0, 1, rows[1][1:] + rows[2][:1])
        redraw.nudge(s, cart, 0, 0, [[0] * 8] + s.entry_pixels.get((cart.bank, cart.addr), rows[2])[1:])
        s.own_tiles |= {(e.bank, e.addr) for e in (rim, body, cart)}

    credits_brothers(s)
    return s


def retint(name, table):
    """The baseline screen with its off-palette colors swapped for the shared ones."""
    s = baseline.baseline(name)
    swap = {pal.rgb555(a): pal.rgb555(b) for a, b in table.items()}
    for p in s.bgpals:
        if p:
            p.colors = [swap.get(c, c) for c in p.colors]
    s.objpals = [(n, [swap.get(c, c) for c in cs]) for n, cs in s.objpals]
    return s


# Gallery Corner keeps its pale pink wall; its reds, oranges, browns, green and blue become ours.
GALLERY = {
    "#fffff6": WHITE,
    "#c53141": RED,
    "#ff6a10": ORANGE,
    "#8b4a00": BROWN,
    "#086a41": DEEP_GREEN,
    "#5a52d5": BLUE,
}
# The night castle keeps its black sky; gold turns yellow and periwinkle cyan.
NIGHT = {
    "#fffff6": WHITE,
    "#f6ac41": YELLOW,
    "#7394e6": CYAN,
    "#ff5a41": RED,
    "#313129": NAVY,
    "#ace6ff": CYAN,
    "#737bac": BLUE,
}

# Gallery Corner's Mario, pointing at the stars (cells 16-19 x 10-16, background tiles the screen shows nowhere else but
# the wall's tile at 19,10), pixel by pixel, x 128-159 and y 80-135: K black, W white, p the wall's pink, R red, S skin,
# B brown, U blue, G gold.
MARIO_PAINTED = (
    "RRWWWWWKKWRWRRWKRRRRKpWWppWWWpWW"  # 80
    "RRWWWWpKKWRRWRWKRRRRRKWWpWpWWWWW"  # 81
    "RRWWWKKKKKKKWRRWKRRRRKWWppWWWpWW"  # 82
    "RRWWKRRRRRRRKKWWKRRRRRKWpWpWWWWW"  # 83
    "RRWKRRRKKKKKRRKWKRRRRRKWppWWWpWW"  # 84
    "RRpKRRRRRKRRKKKKKRRRRRRKpWpWWWWW"  # 85
    "RRppKRRRKKKSKKRRKKRRRRRKppWWWpWW"  # 86
    "RRpppKKKKKSSSSKKSKKRRRRKpWpWWWWW"  # 87
    "RRpppppKKWKSSKWWKSSKRRRRKKWWWpWW"  # 88
    "RRppppWKWKKSKWWKWKSSKRRRRRKWWWWW"  # 89
    "RRppppWKKWKSKWKWKKSSSKRRRRRKWpWW"  # 90
    "RRWppKKKKKKSKWKKKKSSSKRRRRRRKWWW"  # 91
    "RRWWKSSSSSKSKWWKKKSKKKKKKKRRKpWW"  # 92
    "KKWKSSSSSSSKSKWWKSKBBBBKSSKRKWWW"  # 93
    "WWKKSSSSSSSSSSKKSSKBBBBKSSSKKpWW"  # 94
    "WWKKSSSSSSSSSSSSSSSKKBKKKKSKWWWW"  # 95
    "WWWKSSSSSSSSSSSKSSSKKKSKKSSKWpWW"  # 96
    "WWWWKSSSSSSSKSKKKSSSSSSKSSSKWWWW"  # 97
    "KKWWKKSSSSKKKKKKKSSSSSSSSSKWWpWW"  # 98
    "WWKWWKKKKKKKKKKKSSSSSSSSSKpWWWWW"  # 99
    "WKWWKKKKKKKKKKKSSSSSSSKKKpWWWpWW"  # 100
    "KWWKRRRKSSKKRRKSSSSSSKWWpWpWWWWW"  # 101
    "KWKRRRRRKSSKRRKSSSSKKKKWppWWWpWW"  # 102
    "KWKRRRRRKKSSKKSSKKKKKRRKKWpWWWWW"  # 103
    "RKKRRRRKUUKKKKKKKUUUKRRRRKWWWpWW"  # 104
    "RRKRRRKUUUUKKKKUUUUUKRRRRRKWWWWW"  # 105
    "RRWKKRKUUUKUUUKUUUUUKRRRRRKWWpWW"  # 106
    "RRWWKKUKUUKKKKKUKKUUKRRRRRRKWWWW"  # 107
    "RRWWWKKGKUKUUUKKGGKUKRRRRRRKWpWW"  # 108
    "RRWWWKGWGKKUUUKGGGGKKKRRRRKKKWWW"  # 109
    "RRWWWKGGGKKUUUKGGGGKKKRRKKWWWKWW"  # 110
    "RRWWWKKGKKUUUUUKGGKKUUKKWWWKKKWW"  # 111
    "RRWWWKKKKUUUUUUUKKKUUUKWWKWWWKWW"  # 112
    "RRWWWKUUUUUUUUUUUUUUUUKKKWWWKWKW"  # 113
    "RRWWWpKUUUUUUUUUUUUUUUUKWWWKWKKW"  # 114
    "RRWWppKUUUUUUUUUUUUUUUKWWWWKWKKK"  # 115
    "RRWpppKUUUUUUUUUUUUUUUKWWWWWKWKU"  # 116
    "RRpppppKUUUUUUUUUUUUUUKWWKWWWWKU"  # 117
    "RRpppppKUUUUKUUUUUUUUUKWWKWWWKKU"  # 118
    "RRpppppKKUUUUKKKKUUUUUUKKWWWWKUU"  # 119
    "RRRRRRRKKKKUUUUUKUUUUUUUKKKKKUUU"  # 120
    "RWpWpWpKUUUKUUUUKUUUUUKKKKKKUUUU"  # 121
    "WWWWWWKKKKUUUUUUKKUUKKBBBBBKKKKK"  # 122
    "pWpWpKKBBBKKUUUUKKUKBBBBBBBBKWWW"  # 123
    "pWpWpKBBBBBBKKKKUKKBBBBBBBBBBKWW"  # 124
    "WWWWWKBBBBBBBBBBKKBBBBBBBBBBBKWW"  # 125
    "WWWWWKBBBBBBBBBBKKBBBBBBBBBBBKWW"  # 126
    "WWWWWKBBBBBBBBBBKKBBBBBBBBBBBKWW"  # 127
    "pWpWpWKBBBBBBBBKpKBBBBBBBBBBBKWW"  # 128
    "pWpWpWpKKKKKKKKpppKKBBBBBBBKKWWW"  # 129
    "pWpWpWpWppppppppppppKKKKKKKppWWW"  # 130
    "pWpWpWpWWWWWWppppppppppppppWWWWW"  # 131
    "WpWpWpWpWWWWWWWWWWWWWWWWWWWWWWWW"  # 132
    "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW"  # 133
    "WpWpWpWpWWWWWWWWWWWWWWWWWWWWWWWW"  # 134
    "UUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUU"  # 135
)
MARIO_X, MARIO_Y = 128, 80
assert len(MARIO_PAINTED) == 32 * 56
MARIO_LOOK = {"K": INK, "W": WHITE, "p": "#ffdede", "R": RED, "S": MARIO_SKIN, "B": SHOE_BROWN,
              "U": BLUE, "G": GOLD}
# A cell holds four colors. His cells use four palettes in the slots the screen leaves free and
# the wall's own (18,10, 19,11 to 19,13 and 16,14 its pink and red one, 17-19,14 and 16,16 its blue one):
MARIO_FACE = [WHITE, MARIO_SKIN, RED, INK]  # face, eyes, cap's edge, arm, the left button's cell
MARIO_BIB = [GOLD, RED, BLUE, INK]
MARIO_SHOES = [WHITE, SHOE_BROWN, BLUE, INK]  # pant legs and the tops of his shoes
MARIO_FLOOR = [WHITE, "#ffdede", SHOE_BROWN, INK]  # the soles, their shadow and the floor
MARIO_CELLS = {
    "mario_face": "17,10 16,11 17,11 18,11 16,12 17,12 18,12 16,13",
    "mario_bib": "17,13 18,13",
    "mario_shoes": "17,15 18,15 19,15",
    "mario_floor": "16,15 17,16 18,16 19,16",
}
# What a cell's palette lacks is on sprites over it (floats.cell_sprite), in two OBJ palettes the screen leaves free;
# the game shows up to 32 sprites here, so 8 more fit the 40. Under a sprite the background shows the second color, for
# the frames without the sprites.
MARIO_LIT = "UGR"   # OBJ palette: blue, gold, red
MARIO_DARK = "BSp"  # OBJ palette: brown, skin, pink
MARIO_SPRITES = {
    (18, 10): ("S", "p"),        # a pixel of his cheek, over the wall's pink, the closest to skin in that cell
    (18, 11): ("B", "K"),        # the sideburn beside the eye's white
    (19, 11): ("S", "R"),        # the neck beside the wall's pink dots, on one sprite with the next cell's
    (19, 12): ("S", "R"),
    (16, 13): ("UG", "WS"),      # the bib's edge and the left button beside the arm and glove
    (16, 14): ("U", "W"),        # the left pant leg's edge beside the wall
    (16, 15): ("R", "p"),        # the wall's red trim beside the left shoe (lines 120-121: from
                                 # line 124 PUSH A OPEN's ten sprites hide any more there)
    (16, 11): ("p", "W"),        # the wall's pink left of his eyes
}
# the floor's blue line (y 135) under his soles, whose palette has no blue: a sprite row across each
# of the cells 17-19,16 (under them the background is black)
MARIO_LINE = (136, 160, 135)
# The one pixel that gives way: the sole's corner at the floor's left is black. A sprite there would be the eleventh on
# lines 124-131 and a ninth would pass the 40, and a raster would take more time at the load than its pad has.
MARIO_GIVE_WAY = {(135, 128): "K"}


# The pixel outside each rounded corner of the card is the wall's pink or red. The top left cell has the wall's
# palette; the others hold the card's brown shadow, so a sprite draws the pixel, over white or black for the frames
# whose OAM is full.
CARD_CORNERS = {(127, 40): ("p", "W"), (40, 119): ("p", "W"), (127, 119): ("R", "K")}


def mario_painted(x, y):
    return MARIO_PAINTED[(y - MARIO_Y) * 32 + x - MARIO_X]


def mario_cell_pixels(cell):
    cx, cy = cell
    return [(cx * 8 + c, cy * 8 + r) for r in range(8) for c in range(8)]


def gallery_design():
    s = retint("gallery", GALLERY)
    for name, colors in (("mario_face", MARIO_FACE), ("mario_floor", MARIO_FLOOR),
                         ("mario_bib", MARIO_BIB), ("mario_shoes", MARIO_SHOES)):
        s.bgpals.append(baseline.FixedPalette(name, [pal.rgb555(c) for c in colors]))
    for name, cells in MARIO_CELLS.items():
        s.paint(name, cells=cells)
    s.paint("sgb3", cells="5,5")  # the wall's palette: the pixel outside the card's top left corner is pink
    # a panel turning over (poses of group 10) stays orange, like the "?" before it and the star after it
    s.sprite("obj2", [0x01, 0x02, 0x03, 0x04, 0x11, 0x12, 0x13, 0x14, 0x40], 0)
    every = range(len(designs.frames_for(baseline.current.rom, romdata.NAMES.index("gallery"))))
    art = bgredraw.Art(s)

    # every pixel of his cells (but the wall's 16,10 and 19,10) takes its color, or under a sprite the second color
    cells = [(x, y) for y in range(11, 17) for x in range(16, 20)] + [(17, 10), (18, 10)]
    under = dict(MARIO_GIVE_WAY)
    for cell, (on, off) in MARIO_SPRITES.items():
        for x, y in mario_cell_pixels(cell):
            k = on.find(mario_painted(x, y))
            if k >= 0:
                under[(x, y)] = off[k]

    for x in range(*MARIO_LINE[:2]):
        under[(x, MARIO_LINE[2])] = "K"
    classes = {}
    for cell in cells:
        for x, y in mario_cell_pixels(cell):
            classes.setdefault("mario_" + under.get((x, y), mario_painted(x, y)), []).append((x, y))
    for cls, pixels in sorted(classes.items()):
        art.region(cls, every, pixels=pixels)
    for (x, y), (_, below) in CARD_CORNERS.items():
        art.region("mario_" + below, every, pixels=[(x, y)])
    art.colors(**{"mario_" + k: v for k, v in MARIO_LOOK.items()})
    s.compile = art.compile

    # his cells always show the tiles they re-index, so the load writes just those and skips the
    # full bank 1 copy (about 10 frames)
    s.bank1_complete = True

    s.obj("mario_lit", " ".join(MARIO_LOOK[k] for k in MARIO_LIT))
    s.obj("mario_dark", " ".join(MARIO_LOOK[k] for k in MARIO_DARK))
    single = []  # sprites of one pixel go last, as a full OAM (while PUSH A OPEN shows) drops the last ones
    for name, letters in (("mario_dark", MARIO_DARK), ("mario_lit", MARIO_LIT)):
        pixels = {(x, y): mario_painted(x, y) for cell, (on, _) in MARIO_SPRITES.items() if on[0] in letters
                  for x, y in mario_cell_pixels(cell) if mario_painted(x, y) in on}
        pixels.update({q: letter for q, (letter, _) in CARD_CORNERS.items() if letter in letters})
        left = set(pixels)
        for wx, wy in sorted(companions.cover(pixels), key=lambda w: (w[1], w[0])):
            shape = [[0] * 8 for _ in range(8)]
            mine = {(x, y) for x, y in left if wx <= x < wx + 8 and wy <= y < wy + 8}
            if len(mine) == 1:
                wx, wy = (v // 8 * 8 for v in min(mine))
            for x, y in mine:
                shape[y - wy][x - wx] = letters.index(pixels[(x, y)]) + 1
            left -= mine
            cell = (wx // 8, wy // 8)  # the record waits for the cell at the window's corner
            sprite = (cell, designs.shown_tile("gallery", cell), name, shape, wx % 8, wy % 8)
            single.append(sprite) if len(mine) == 1 else floats.cell_sprite(s, *sprite)

        assert not left

    line = [[MARIO_LIT.index("U") + 1] * 8] + [[0] * 8 for _ in range(7)]
    for wx in range(MARIO_LINE[0], MARIO_LINE[1], 8):
        cell = (wx // 8, MARIO_LINE[2] // 8)
        floats.cell_sprite(s, cell, designs.shown_tile("gallery", cell), "mario_lit", shape=line, dy=MARIO_LINE[2] % 8)
    for sprite in single:
        floats.cell_sprite(s, *sprite)
    return s


SCREENS = [page("page_" + n) for n in PAGES]
SCREENS += [ending_design()]
SCREENS += [gallery_design(), retint("castle", NIGHT), credits_design()]
