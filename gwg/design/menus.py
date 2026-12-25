"""Game Select, the four mode selects, and the text pages in the vivid colors of Game & Watch
Gallery 2 and 3."""

import baseline, companions, design, designs, floats, romdata
from vivid import BLUE, CYAN, DEEP_GREEN, GREEN, INK, NAVY, ORANGE, RED, WHITE, YELLOW

# yellow stage, blue plates, orange rollers; the cursor row is sprites (wider plate and two icons)
select = baseline.baseline("select")
select.bg("field", slot=0, E=YELLOW, L=WHITE, D=ORANGE, K=INK)
select.bg("plate", slot=1, E=WHITE, L=BLUE, D=YELLOW, K=INK)
select.bg("header", slot=2, E=WHITE, L=CYAN, D=BLUE, K=INK)
select.bg("roller", slot=3, E=WHITE, L=ORANGE, D=RED, K=INK)
select.bg("bar", slot=4, E=WHITE, K=NAVY)
# the ornament hangs over the yellow wall: its light shade gives way to white
select.bg("ornament", slot=5, E=YELLOW, W=WHITE, L=WHITE, D=BLUE, K=INK)
select.bg("pole", slot=6, E=YELLOW, L=ORANGE, D=RED, K=INK)  # an open rack's pole, and the pin under the racks
select.rules = []
select.paint("field", rect=(0, 0, 31, 17))
select.paint("header", rect=(0, 0, 31, 2))
select.paint("ornament", rect=(14, 3, 17, 3))
select.paint("plate", rect=(11, 4, 20, 15))
select.paint("roller", rect=(7, 4, 7, 15))
select.paint("roller", rect=(24, 4, 24, 15))
select.paint("pole", cells="7,16 24,16")
select.paint("field", tiles=[0x16, 0x17])
select.paint("header", cells="0,0 31,0")
select.mark("E", [(112, 26), (113, 27), (122, 28), (132, 28), (143, 27), (143, 26)])
select.paint("bar", rect=(0, 17, 31, 17))
# the cursor sprites draw the plate's ends and icons: fill must match the plate, so BLUE
select.objpals = []
select.sprite_rules = []
select.obj("cursor", " ".join((WHITE, BLUE, INK)))
select.sprite("cursor", range(256))


# The star racks: rolled up, a game's rack is the thick roller, its clip and a knob; with stars, the state's init draws
# it open over the wall's cells (0A:49D8), and the engine gives those cells the attributes here (src/racks.asm).
# Yellow stars on white with orange shades, the wall yellow round them, the pole orange and red.
RACK_ROWS = (0x10, 0x11, 0x12, 0x13, 0x14, 0xA4, 0xC4)
CLIPS = {"left": (0xA1, 0xB1, 0xC1), "right": (0xA3, 0xB3, 0xC3)}
PIN = 0xB2
POLES = {"left": (0xA5, 0xB5, 0xC5), "right": (0xA6, 0xB6, 0xC6)}
PLATE_CORNERS = {0x93: (0, 0), 0x90: (7, 0), 0x95: (0, 7), 0x92: (7, 7)}  # the pixel outside a plate's rounded corner
WALL, PAPER, SHADE, LINE = 0, 1, 2, 3  # field's indexes: yellow, white, orange, black


def rack_row(t, px):
    """a tile of the open rack in field's indexes: the wall above its edge, white paper, yellow stars"""
    out = []
    for r, row in enumerate(px):
        black = [c for c, v in enumerate(row) if v == 3]
        line = []
        for c, v in enumerate(row):
            if t in (0x10, 0xA4) and r < 2:
                line.append(v)  # the wall and its white specks
            elif v:
                line.append(LINE if v == 3 else SHADE)
            else:
                star = len(black) > 1 and black[0] < c < black[-1]
                line.append(WALL if star else PAPER)
        out.append(line)
    return out


def rack_clip(side, k, px):
    """the clip at the rack's far end: a white rim, an orange knob, the rack's paper beside it"""
    inner = (6, 7) if side == "left" else (0, 1)
    out = [list(row) for row in px]
    for r in range(8):
        for c in range(8):
            if c in inner and (k, r) >= (0, 3) and (k, r) < (2, 6):
                out[r][c] = {0: PAPER, 3: LINE}.get(px[r][c], SHADE)
            elif k == 1 and not px[r][c]:
                out[r][c] = PAPER  # the knob's shine
    return out


def rack_pole(side, k, px):
    """the pole in pole's indexes; the rack's one column of paper in these cells joins the edge's shade"""
    inner = (0, 1) if side == "left" else (6, 7)
    return [
        [1 if c in inner and v != 3 and (k, r) >= (0, 3) else v for c, v in enumerate(row)] for r, row in enumerate(px)
    ]


def compile_select(frames):
    s = design.Screen.compile(select, frames)
    tile = frames[0].tile
    yellow = s.bgpals[s.palette_index("plate")].where["D"]
    for t, (r, c) in PLATE_CORNERS.items():
        s.bank1[t] = [list(row) for row in tile(t)]
        s.bank1[t][r][c] = yellow
    shown = frames[0].bgmap()
    ours = {*PLATE_CORNERS, PIN, *CLIPS["left"], *CLIPS["right"]}
    for y in range(18):
        for x in range(32):
            if shown[y][x] in ours:
                s.attr[y][x] |= 8
    s.bank1[PIN] = [
        [v if 3 in row and row.index(3) < c < 7 - row[::-1].index(3) or v == 3 else 0 for c, v in enumerate(row)]
        for row in tile(PIN)
    ]  # no white for the wall's specks in its cells
    for t in RACK_ROWS:
        s.bank1[t] = rack_row(t, tile(t))
    for side in CLIPS:
        for k in range(3):
            s.bank1[CLIPS[side][k]] = rack_clip(side, k, tile(CLIPS[side][k]))
            s.bank1[POLES[side][k]] = rack_pole(side, k, tile(POLES[side][k]))
    s.bank1_complete = True
    field, pole = s.palette_index("field"), s.palette_index("pole") | 8
    s.racks = {}
    for side, columns in (("left", range(7, 0, -1)), ("right", range(24, 31))):
        blocks = []
        for stars in range(6):
            block = []
            for y in range(4, 7):
                # from the pole outward: the pole (still the thick roller until the rack is all the way out), a cell
                # per star, the clip, the wall
                end = pole if stars == 5 else s.attr[y][columns[0]]
                row = [end] + [field | 8] * (stars + 1) + [field] * (5 - stars)
                block += row[::-1] if side == "left" else row
            blocks.append(block)
        s.racks[side] = blocks

    return s


select.compile = compile_select


# The mode selects' colors: a pale yellow and tan border, and a light gray Game Boy with peach and orange buttons on a
# white card. The plates are blue, as on Game Select, and HighScore is yellow.
FRAME = ("#fff0a0", "#e8b868")  # the border's two grays
GROUND = ("#9ce07c", "#4aa83c")  # the strip under the scenery
BODY = ("#e8e8e8", "#ffb478", "#e0603c")  # the Game Boy's white, light gray (d-pad, buttons) and dark gray
EDGE = "#a8a8a8"  # its rim on the card
LABEL_ENDS = {(5, 9): [(r, 7) for r in range(6)], (14, 9): [(0, 0)]}  # map cell: the strip's pixels there


def mode_screen(name):
    """Framed panel with blue plates (the chosen one is blue, the others white) over a white
    diagram card with a light gray Game Boy Color."""
    s = baseline.baseline(name)
    s.bg("frame", slot=0, E=WHITE, L=FRAME[0], D=FRAME[1], K=INK)
    s.bg("panel", slot=1, E=WHITE, L=BLUE, D=NAVY, K=INK)
    s.bg("ground", slot=2, E=WHITE, L=GROUND[0], D=GROUND[1], K=INK)
    s.bg("body", slot=3, W=BODY[0], L=BODY[1], D=BODY[2], K=INK)
    s.bg("edge", slot=4, E=WHITE, W=BODY[0], L=EDGE, D=EDGE, K=INK)
    s.bg("card", slot=5, E=WHITE, K=INK)

    # yellow letters on the panel's white. The insides of the letters are enclosed paper, re-indexed in bank 1 so they
    # can differ from the paper around them.
    s.bg("score", slot=6, E=WHITE, W=YELLOW, K=INK)
    # the cells that hold an end of the Game Boy's label strip and its rim, the same grays in the art; they have no
    # black, so there K is the strip (compile_mode)
    s.bg("label", slot=7, E=WHITE, W=BODY[0], L=EDGE, D=EDGE, K=BODY[2])

    # The survey counts sprites over these cells in Manhole's mode select that could go behind the background: Manhole
    # Modern's people, in the frames where the game hands back to this screen. None passes behind the HighScore cells on
    # it (3000 frames of each mode select looked at), so the letters' insides may change index.
    s.behind_pixels = {
        cell: mask
        for cell, mask in designs.behind_pixels(romdata.NAMES.index(name), 20).items()
        if not (5 <= cell[0] <= 10 and 1 <= cell[1] <= 2)
    }

    # the Game Boy's outline has gaps, so without this the card's white leaks into its body
    s.close_gaps = True
    s.rules = []
    s.paint("card", rect=(0, 9, 19, 17))
    s.paint("edge", rect=(5, 9, 5, 17))
    s.paint("edge", rect=(14, 9, 14, 17))
    s.paint("edge", rect=(5, 17, 14, 17))
    s.paint("body", rect=(6, 9, 13, 16))
    s.paint("label", cells=list(LABEL_ENDS))
    s.paper(rect=(0, 9, 4, 17))
    s.paper(rect=(15, 9, 19, 17))
    s.paint("frame", rect=(0, 0, 19, 8))

    # the plates can sit anywhere in rows 3-6, so the scenery there shares their colors
    s.paint("panel", rect=(1, 1, 18, 6))
    s.paint("score", rect=(5, 1, 10, 2))

    # the panel's paper left of HighScore grows in around the letters; what it can't reach is
    # the letters' insides
    s.paper(cells="4,1 4,2")
    s.paint("ground", rect=(1, 7, 18, 7))
    s.objpals = []
    s.sprite_rules = []
    s.obj("ui", " ".join((WHITE, YELLOW, INK)))
    s.sprite("ui", range(256))

    def compile_mode(frames):
        design.Screen.compile(s, frames)
        strip = s.bgpals[s.palette_index("label")].where["K"]
        for (x, y), pixels in LABEL_ENDS.items():
            t = frames[0].bgmap()[y][x]
            s.bank1[t] = [list(row) for row in s.bank1.get(t, frames[0].tile(t))]
            for r, c in pixels:
                s.bank1[t][r][c] = strip
            s.attr[y][x] |= 8
        return s

    s.compile = compile_mode
    return s


# The hint card's bottom corners (3 x 3 cells, rows 14-16), a letter per pixel: the corners behind the mushroom and the
# fire flower are the frame's yellow, and the mushroom's stem is shaded orange at its foot.
MUSHROOM_CORNER = """
yyyyyykkkkkkyyyyyywwwwww
yyyykkyrrrrykkyyyyywwwww
yykkwkrrrrrrkwkkyyyywwww
ykwwwkrrrrrrkwwwkyyyywww
kwwrkrrrrrrrrkrwwkyyyyww
owkkrrrrrrrrrrkkwykyyyyw
kkrrrrkkkkkkrrrrkkkyyyyy
orrrrkwwwwwwkrrrrokyyyyy
rrrrkwwwwwwwwkrrrrykyyyy
orrrkwwwwwwwwkrrroykyyyy
orrrkrwwwwwwrkrrroykyyyy
kkorrkrrrrrrkrrokkkkyyyy
rwkoorkkkkkkrookwrokyyyy
rrwkooooooooookwrrykyyyy
orrkooooooooookrrykyyyyy
yyokkkkkkkkkkkkoyykyyyyy
kkkkrwwwwwwwwrkkkkyyyyyy
yykowwwwwwwwwwokyyyyyyyy
yykorwwwwwwwwrokyyyyyyyy
yykkyooooooooykkyyyyyyyy
yyykkkkkkkkkkkkyyyyyyyyy
yyyyyyyyyyyyyyyyyyyyyyyy
kkkkkkkkkkkkkkkkkkkkkkkk
wwwwwwwwwwwwwwwwwwwwwwww
"""
FLOWER_CORNER = """
wwwwwwyyykkowwwwwwwwokko
wwwwwyyykywoooooooooowok
wwwwyyyykwoowwwwwwwwoowk
wwwyyyykywowogoooogowowo
wwyyyyykwwgwgwwwwwwgwgww
wyyyyyykowgwgkkkkkkgwgwo
yyyyyyykywggowwwwwwoggwo
yyyyyyyykooggkkkkkkggook
yyyyyyyykgooowwwwwwooogk
yyyyyyyyykkggooooooggkky
yyyyyyyyyyykkkkkkkkkkyyy
yyyyyyyyyyyyyykkkkyyyyyy
yyyyyykkkkyyyykggkyyyykk
yyyyykywwykkyykggkyykkyw
yyyyykwoowogkykggkykgowo
yyyyykogoooogkkggkkgoooo
yyyyykogggoookkggkkooogg
yyyyykggggggookkkkoogggg
yyyyyykggggggggkkggggggg
yyyyyyykkkggggkkkkggggkk
yyyyyyyygkkkkkkkkkkkkkkg
yyyyyyyyyyyyyyyyyyyyyyyy
kkkkkkkkkkkkkkkkkkkkkkkk
wwwwwwwwwwwwwwwwwwwwwwww
"""
CORNER_COLORS = dict(y=YELLOW, k=INK, r=RED, w=WHITE, o=ORANGE, g=DEEP_GREEN)


def corner(s, art, cx, cy, names):
    """Paint the 3 x 3 cells from cx,cy with `art`. A cell takes the first of the palettes `names`
    that holds the most of its pixels: the yellow corner beside the art's own four colors is five,
    one more than a tile has, so a few pixels where the art meets the corner take the nearest
    color the cell's palette has, under a sprite in their own. -> {(x, y): rows of role letters} for the cells'
    pixels, {(x, y): color letter} for the screen pixels sprites draw"""
    rows = art.split()
    rgb = {
        k: tuple(int(v.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))
        for k, v in CORNER_COLORS.items()
    }
    hues = {}  # palette name -> {color letter: role}
    for n in names:
        p = s.bgpals[s.palette_index(n)]
        hues[n] = {}
        for role in "EFGHLDK":
            if role in p.where:
                v = p.colors[p.where[role]]
                for k in rgb:
                    if design.palmod.rgb555(rgb[k]) == v:
                        hues[n].setdefault(k, role)

    out, lost_pixels = {}, {}
    for y in range(3):
        for x in range(3):
            px = [rows[y * 8 + r][x * 8 : x * 8 + 8] for r in range(8)]
            lost = lambda n: sum(ch not in hues[n] for row in px for ch in row)
            n = min(names, key=lost)
            near = lambda ch: min(
                hues[n], key=lambda k: sum((a - b) ** 2 for a, b in zip(rgb[k], rgb[ch]))
            )
            s.paint(n, cells=[(cx + x, cy + y)])
            out[(cx + x, cy + y)] = [
                "".join(hues[n][ch if ch in hues[n] else near(ch)] for ch in row) for row in px
            ]
            for r, row in enumerate(px):
                for c, ch in enumerate(row):
                    if ch not in hues[n]:
                        lost_pixels[((cx + x) * 8 + c, (cy + y) * 8 + r)] = ch

    return out, lost_pixels


# the tip of the flower's right leaf lies past its 3 x 3 cells: orange as in its left twin
LEAF_TIP = {(152, 126): "o", (153, 127): "o", (153, 128): "o"}
CORNER_SPRITE = "oyw"  # the letters of the sprites' palette


# The braid runs on behind the star's four corners. Their cells are in the disc's palette, which has no room for the
# braid's red and white, so sprites draw those pixels (R, W, Y; "." clear).
STAR_CORNERS = {
    (8, 0): "RRR..RR. WRRR.R.. .RR.R... RRR..... ........ RR...... R....... ........",
    (11, 0): ".RR..RRR ..R.RRRW ...R.RR. .....RRR ........ ......RR .......R ........",
    (8, 2): "........ ........ R....... Y....... ........ WW...... YY...... ........",
    (11, 2): "........ ........ ........ .......Y ........ ......Y. ......RR ........",
}


def text_page(name):
    """Red and yellow braid around a white page; one layout for the 18 text pages."""
    s = baseline.baseline(name)

    # the page is white and black, which the braid's palette holds too, so slot 1 is free for the
    # fire flower's yellow corner
    s.bg("braid", slot=0, E=WHITE, L=YELLOW, D=RED, K=INK)
    s.bg("flower_yellow", slot=1, E=WHITE, L=YELLOW, D=DEEP_GREEN, K=INK)
    s.bg("disc", slot=2, W=YELLOW, L=BLUE, D=NAVY, K=INK)
    s.bg("discbase", slot=3, E=WHITE, L=BLUE, D=NAVY, K=INK)
    s.bg("vine", slot=4, E=WHITE, L=GREEN, D=DEEP_GREEN, K=INK)
    s.bg("mushroom", slot=5, E=WHITE, L=RED, D=ORANGE, K=INK)
    s.bg("flower", slot=6, E=WHITE, L=ORANGE, D=DEEP_GREEN, K=INK)
    s.bg("flower_orange", slot=7, E=YELLOW, L=ORANGE, D=DEEP_GREEN, K=INK)
    s.rules = []
    s.paint("braid", rect=(0, 0, 19, 17))
    s.paint("vine", cells="2,3 3,3 4,3 2,4 2,5 15,3 16,3 17,3 17,4 17,5")
    s.paint("disc", rect=(8, 0, 11, 2))
    s.paint("discbase", rect=(8, 3, 11, 3))

    # the mushroom's cells that show yellow take the braid's palette (white, yellow, red, black)
    art, over_mushroom = corner(s, MUSHROOM_CORNER, 1, 14, ("mushroom", "braid"))
    flower, over_flower = corner(s, FLOWER_CORNER, 16, 14, ("flower", "flower_yellow", "flower_orange"))
    art.update(flower)
    s.paint("flower_yellow", cells="19,15 19,16")

    # the corners' cells always show the tiles they re-index, so the load writes just those and
    # skips the full bank 1 copy, which made every text page about 7 frames slower to load
    s.bank1_complete = True

    def classify(frame):
        sem, m = design.Screen.classify(s, frame)
        for (x, y), rows in art.items():
            for r in range(8):
                sem[y * 8 + r][x * 8 : x * 8 + 8] = list(rows[r])
        return sem, m

    s.classify = classify
    # the choice box (save_prompt, bgm_mute) is drawn behind the black text, so it stays light
    s.objpals = []
    s.sprite_rules = []
    s.obj("cursor", " ".join((YELLOW, ORANGE, INK)))
    s.sprite("cursor", range(256))
    s.obj("star_braid", " ".join((RED, WHITE, YELLOW)))
    for cell, rows in STAR_CORNERS.items():
        shape = [[" RWY".index(ch) if ch != "." else 0 for ch in row] for row in rows.split()]
        floats.cell_sprite(s, cell, designs.shown_tile(name, cell), "star_braid", shape=shape)
    s.obj("corner", " ".join(CORNER_COLORS[ch] for ch in CORNER_SPRITE))
    for pixels in (over_mushroom, {**over_flower, **LEAF_TIP}):
        left = dict(pixels)
        for wx, wy in companions.cover(pixels):
            shape = [[0] * 8 for _ in range(8)]
            for (x, y), ch in list(left.items()):
                if wx <= x < wx + 8 and wy <= y < wy + 8:
                    shape[y - wy][x - wx] = CORNER_SPRITE.index(ch) + 1
                    del left[(x, y)]
            cell = (wx // 8, wy // 8)
            floats.cell_sprite(s, cell, designs.shown_tile(name, cell), "corner", shape=shape, dx=wx % 8, dy=wy % 8)
        assert not left

    return s


MODES = "fire_mode manhole_mode octopus_mode oil_mode"
PAGES = (
    "welcome save_prompt secret hint_0 hint_1 hint_2 hint_3 hint_4 hint_5 hint_6 hint_7 bgm_mute "
    "all_eight rank_manhole rank_fire rank_octopus rank_oil rank_all_four"
)

SCREENS = [select]
SCREENS += [mode_screen(n) for n in MODES.split()]
SCREENS += [text_page(n) for n in PAGES.split()]
