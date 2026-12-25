"""Title: a lit stage in the colors of Game & Watch Gallery 2 and 3, with the DX mark beside the
GAME & WATCH logo."""

import collections

import baseline, dxmark, floats, redraw
from vivid import DEEP_GREEN, GREEN, INK, LCD_DARK, MARIO_RED, MARIO_SKIN, ORANGE, RED, WHITE, YELLOW

PURPLE, RIBBON_PINK = "#9429ff", "#ff8cde"

title = baseline.baseline("title")
# white light, yellow beams, red curtains
title.bg("stage", slot=0, E=WHITE, L=YELLOW, D=RED, K=INK)
title.bg("panel", slot=1, E=WHITE, L=ORANGE, D=RED, K=INK)
title.bg("ribbon", slot=2, E=WHITE, L=RIBBON_PINK, D=PURPLE, K=INK)
title.bg("bar", slot=3, E=WHITE, L=GREEN, D=DEEP_GREEN, K=INK)
# The DX mark: D and X in the GAME & WATCH logo's orange with its black outline, 11 pixels tall (the logo's own
# letters are 14), drawn like the logo's lettering
LOGO_D = [
    "#######..",
    "########.",
    "##....###",
    "##.....##",
    "##.....##",
    "##.....##",
    "##.....##",
    "##.....##",
    "##....###",
    "########.",
    "#######..",
]
LOGO_X = [
    "###...###",
    "###...###",
    ".###.###.",
    ".###.###.",
    "..#####..",
    "...###...",
    "..#####..",
    ".###.###.",
    ".###.###.",
    "###...###",
    "###...###",
]


def dx_mark():
    """the two letters in index 1 with a one-pixel outline in index 3, in the middle of 32 x 16; they stand three
    pixels apart, as the logo's do, so each has an outline of its own"""
    gap = 3
    grid = dxmark.blank()
    width, height = len(LOGO_D[0]) + gap + len(LOGO_X[0]), len(LOGO_D)
    left, top = (dxmark.WIDTH - width) // 2, (dxmark.HEIGHT - height) // 2
    dxmark.put(grid, LOGO_D, left, top, lambda r: 1)
    dxmark.put(grid, LOGO_X, left + len(LOGO_D[0]) + gap, top, lambda r: 1)
    return dxmark.digits(dxmark.outlined(grid))


title.bg("dx", slot=4, E=WHITE, L=ORANGE, K=INK)

title.paint("stage", rect=(0, 0, 19, 15))
title.paint("panel", rect=(5, 0, 14, 6))
title.paint("ribbon", rect=(2, 7, 17, 9))
# The ribbon's tails hang below it at both ends: the same purple, or they show as red blocks.
# Columns 1 and 18 hold only the tips' outlines beside the curtains' edges, so they stay stage.
title.paint("ribbon", rect=(2, 10, 3, 11))
title.paint("ribbon", rect=(16, 10, 17, 11))
title.paint("bar", rect=(0, 16, 19, 17))
# Beside the logo, above the TM: clear of the ribbon, of Mario, and of the Interrupt Save box, which shows a saved
# game's name under the ribbon.
title.stamp(15, 4, dx_mark(), "dx")

# Mario is sprites in white, one light tone and black, and every frame of sprite group 0 is him. Gallery 2's colors: the
# gray of cap, shirt and shoes red; face and hands, white in the game like each other, skin and white gloves; their gray
# shading skin on the face and black lines on the hands.
title.objpals = []
title.obj("obj0", " ".join((WHITE, RED, INK)))
title.obj("obj1", " ".join((YELLOW, ORANGE, INK)))
title.obj("mario", " ".join((WHITE, MARIO_RED, INK)))
title.obj("face", " ".join((MARIO_SKIN, MARIO_RED, INK)))
# the Game Boy he pulls out: a light gray body with a dark green screen, like the real one (white, it would show as an
# outline on the white stage)
GB_BODY, GB_SCREEN = "#c8c4bc", LCD_DARK
title.obj("device", " ".join((GB_BODY, GB_SCREEN, INK)))
# Two colors twice, so a cell whose white and gray are both skin, or whose white is black, keeps
# the game's own indexes: a re-indexed tile costs load time (VRAM bank 1), and the title's load
# has to fit in its fixed length (load_pad.json).
title.obj("skin", " ".join((MARIO_SKIN, MARIO_SKIN, INK)))
title.obj("dark", " ".join((INK, MARIO_RED, INK)))
# the eyes' white, in the face's cells
title.obj("eyes", " ".join((MARIO_SKIN, WHITE, INK)))
# Up at his face the Game Boy shares cells with his fists: his white gloves and its gray body, in
# a palette past the eight that takes the device's slot, free whenever he isn't holding it out
# (floats.py).
floats.palette(title, "held", " ".join((WHITE, GB_BODY, INK)), fallback="eyes")
floats.lenders(title, ["device"])


class Figure(redraw.Figure):
    def tile_classes(self):
        """as redraw's, but a pixel that a front entry always hides (0:10 shows 3A's top row
        behind 12) takes the class of the tile's visible pixels of its index, the most common
        where they differ (it is never seen, so it only needs a color the tile already has)"""
        out = super().tile_classes()
        seen = {(t, r, c) for p in self.poses.values() for row in p.source for (t, r, c) in
                ((self.key(p.entries[s[0]]), s[1], s[2]) for s in row if s)}
        for t, px in self.pixels.items():
            for i in (1, 2):
                shown = collections.Counter(out[t][r][c] for r in range(8) for c in range(8)
                                            if px[r][c] == i and (t, r, c) in seen)
                if not shown:
                    continue
                most = max(sorted(shown), key=lambda k: shown[k])
                for r in range(8):
                    for c in range(8):
                        if px[r][c] == i and (t, r, c) not in seen:
                            out[t][r][c] = most

        return out


# 15-18 repeat 1-3; 14 (a raised hand) shows after a press
mario = Figure(title, 0, range(19))


def flood(pose, seeds, indexes=(1, 2)):
    return redraw.flood(pose, [tuple(int(v) for v in p.split(",")) for p in seeds.split()], indexes)


# a seed in each hand of each pose, and in the frame and screen of the Game & Watch in 0:8
FISTS = "16,26 3,29"
HANDS = {0: FISTS, 1: "12,26 12,24 3,29", 2: FISTS, 3: "2,26 20,26", 4: "24,26 4,18", 5: FISTS,
         6: "16,26", 7: "16,26", 8: "24,26 8,20", 9: "2,19 10,18", 10: "2,18 9,17",
         11: FISTS, 12: FISTS, 13: FISTS, 15: "12,26 12,24 3,29", 16: "12,26 12,24 3,29",
         17: FISTS, 18: "2,26 20,26"}
# 0:14's raised hand is fingers in a box beside his ear
HAND_BOXES = {14: (16, 16, 23, 26)}
# Up at his face (0:9, 0:10) he holds it between his fists, seen from the back: its body only.
DEVICE = {8: "2,17 5,19 1,16 1,26 2,25", 9: "5,16", 10: "5,15"}
# the gray pixels that round its two left corners outside the outline are the body's, not screen
DEVICE_CORNERS = {8: [(1, 16), (1, 26)]}
WRIST = {9: [(2, 23), (3, 23)], 10: [(2, 22), (3, 22)]}
CUFF = {4: [(12, 21), (13, 21), (12, 22), (11, 23)], 8: [(12, 21), (13, 21), (12, 22)]}
SHOULDER_EDGE = {9: (13, 20, 15, 23), 10: (13, 19, 15, 22)}
# with both hands at his face (0:9, 0:10) the shirt's shoulder rises into the face's rows
SHOULDERS = {9: (13, 19, 23, 21), 10: (13, 18, 23, 20)}
# the open mouths of 0:4 and 0:8 reach one row lower
CHINS = {4: [(17, 21), (18, 21), (19, 21)], 8: [(17, 21), (18, 21), (19, 21)]}
# His mouth is open in two poses, pointing (0:4) and holding the Game Boy out (0:8): a seed inside each, for the six
# white and gray pixels under the mustache, inside the mouth's black edge. They are red, which the mouth's cell has
# already for the shirt's edge in its bottom rows.
MOUTHS = {4: "17,19", 8: "17,19"}
# Walking in, his front shoe tips up and the game draws its sole white; it is black here: a seed in each sole.
SOLES = {1: "1,36", 3: "5,36", 15: "22,36", 16: "22,36", 18: "18,36"}


for f, pose in mario.poses.items():
    cap = next(at for e, at in zip(pose.entries, pose.at) if e.tile == 0)
    head = pose.interior((0, cap[1] + 8, pose.width - 1, cap[1] + 20), (1, 2), edge=True)
    mario.region("skin", f, pixels=head + CHINS.get(f, []), of="white gray")
    # the game's gray at the top of the nose, one pixel outside its black outline on each of two rows, is the stage's
    # white (every pose but 0:9 and 0:10, whose nose meets his fist, has the same two)
    clear = lambda x, y: not pose.inside(x, y) or not pose.index[y][x]
    nose = [(x, y) for x, y in head if cap[1] + 12 <= y <= cap[1] + 13 and pose.index[y][x] == 2
            and any(clear(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
    mario.region("white", f, pixels=nose, of="skin")
    if f in MOUTHS:
        mouth = sorted(flood(pose, MOUTHS[f]))
        assert len(mouth) == 6, "pose 0:%d: the mouth's inside is %d pixels" % (f, len(mouth))
        mario.region("mouth", f, pixels=mouth, of="skin")
    if f in SHOULDERS:
        mario.region("gray", f, rect=SHOULDERS[f], of="skin")
    # The cap's gray back reaches down beside the ear, in cell 12, the cap's red. Its one pixel in the face's cell
    # beside, which has skin, the eyes' white and black, is black like the brim beside it.
    back = [(x, y) for x, y in head if y <= cap[1] + 10 and pose.index[y][x] == 2]
    in12 = lambda x, y: pose.entries[pose.source[y][x][0]].tile == 0x12
    mario.region("gray", f, pixels=[p for p in back if in12(*p)], of="skin")
    mario.region("black", f, pixels=[p for p in back if not in12(*p)], of="skin")
    # The whites of his eyes: the white of the face in the four rows under the cap's brim, between
    # the outlines at the front and back of the eyes (the art faces left; 0:11 and 0:15-18 mirror
    # it). The rows under them are cheek and nose.
    flipped = next(mario.rom.u8(e.bank, e.addr + 3) & 0x20 for e in pose.entries if e.tile == 0)
    ex = (cap[0] - 3, cap[0] + 3) if flipped else (cap[0] + 4, cap[0] + 10)
    # Pulling the Game Boy out and playing it (0:6, 0:7, 0:9, 0:10) he looks down: the game draws the top of each pupil
    # gray, which is the eye's white too, so the pupils sit low in white eyes.
    eyes = [(x, y) for y in range(cap[1] + 9, cap[1] + 13) for x in range(ex[0], ex[1] + 1)
            if pose.inside(x, y) and pose.index[y][x] in (1, 2)]
    mario.region("eye", f, pixels=eyes, of="skin")
    # the column between his eyes, between the two dark marks under the brim (the art faces left;
    # mirrored, it is the mirror of that column), from the brim down to the nose
    between = cap[0] + 1 if flipped else cap[0] + 6
    mario.region("skin", f, pixels=[(x, y) for x, y in eyes if x == between], of="eye")
    # his hands are white gloves with black lines, in every pose
    for name, light, dark in ((HANDS, "white", "line"), (DEVICE, "body", "screen")):
        shape = flood(pose, name.get(f, ""))
        if name is HANDS and f in HAND_BOXES:
            shape |= set(pose.interior(HAND_BOXES[f], (1, 2), edge=True))
        mario.region(light, f, pixels=[(x, y) for x, y in shape if pose.index[y][x] == 1])
        mario.region(dark, f, pixels=[(x, y) for x, y in shape if pose.index[y][x] == 2])
    mario.region("body", f, pixels=DEVICE_CORNERS.get(f, []))
    # Up at his face its top row lies in the cell of his eyes, whose palette has white but not
    # the gray body: the top edge catches the light, white
    if f in (9, 10):
        shape = flood(pose, DEVICE[f])
        top = min(y for _, y in shape)
        mario.region("white", f, pixels=[(x, y) for x, y in shape if y == top])
        # and the cell under it holds his left fist and two red pixels of sleeve below it: those
        # two are black, so the cell is white, gray body and black
        mario.region("black", f, pixels=WRIST[f], of="gray")
        # the cell of his right fist holds his cheek beside it and the shirt's shoulder below:
        # the shoulder's pixels in that cell are black, so the cell is skin, white and black
        mario.region("black", f, rect=SHOULDER_EDGE[f], of="gray")
    # Pointing (0:4) and holding it out (0:8), the cell of his chin holds the top of his white
    # glove and a few pixels of red sleeve at its wrist: those are black, so the cell is skin,
    # white and black
    mario.region("black", f, pixels=CUFF.get(f, []), of="gray")
    # the fingertip of the hand at his side reaches into the shoes' cells (red and white): white
    tips = [(x, y) for x, y in flood(pose, HANDS.get(f, "")) if y >= cap[1] + 32]
    mario.region("white", f, pixels=tips)
    if f in SOLES:
        sole = sorted(flood(pose, SOLES[f], (1,)))
        assert len(sole) in (8, 13), "pose 0:%d: the sole is %d pixels" % (f, len(sole))
        mario.region("black", f, pixels=sole, of="white")
    # the buttons, white with gray, share cells with a hand or with the shirt: with the gloves
    # white they keep the game's own white, in the shirt's palette of white and red
redraw.recolor(
    title, mario,
    {"outline": INK, "black": INK, "gray": MARIO_RED, "white": WHITE, "skin": MARIO_SKIN,
     "line": INK, "screen": GB_SCREEN, "body": GB_BODY, "eye": WHITE, "mouth": MARIO_RED},
    ["skin", "dark", "mario", "face", "device", "eyes", "held"],
)
# where a palette holds a color twice, the game's own index for it
colors = dict(title.objpals)
colors.update({name: cs for name, cs, _ in title.floats})
for key, e in {(e.bank, e.addr): e for p in mario.poses.values() for e in p.entries}.items():
    px, game = title.entry_pixels[key], mario.pixels[mario.key(e)]
    cs = colors[title.entry_palette[key]]
    px = [[g if i and cs[g - 1] == cs[i - 1] else i for i, g in zip(a, b)]
          for a, b in zip(px, game)]
    if px == game:
        del title.entry_pixels[key]
    else:
        title.entry_pixels[key] = px
# group 0's frames never seen drawn show the same tiles: give each tile Mario's palette for it
by_palette = {}
for e, name in ((e, title.entry_palette[(e.bank, e.addr)])
                for p in mario.poses.values() for e in p.entries):
    by_palette.setdefault(name, set()).add(e.tile)
for name, tiles in sorted(by_palette.items()):
    title.sprite(floats.names(title).get(name, name), sorted(tiles), 0)

SCREENS = [title]
