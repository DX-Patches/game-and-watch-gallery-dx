"""The "DX" marks for the title screens, one per game.

A mark is rows of digits, the hardware color indexes of its pixels: 0 = paper, 3 = outline,
1 and 2 = the mark's two colors (what they are is up to the game's palette). gallery() is
18 x 16 pixels, the others 32 x 16.

  gallery()  Game Boy Gallery: thin upright letters built like its logo's, 1 above and 2
             below, with the logo's thin outline and no shadow
  ribbon()   Game & Watch Gallery: a banner (1) with the letters and two sparks in 2
  wave()     Wave Race: slanted letters (1, with 2 in their lower part) over a wave with a
             crest in 1 and water in 2, which has no outline
"""

import math

WIDTH, HEIGHT = 32, 16

BANNER_D = [
    "#####..",
    "######.",
    "##..###",
    "##...##",
    "##...##",
    "##..###",
    "######.",
    "#####..",
]
BANNER_X = [
    "##...##",
    "##...##",
    ".##.##.",
    "..###..",
    "..###..",
    ".##.##.",
    "##...##",
    "##...##",
]
SPARK = [
    "..#..",
    ".###.",
    "#####",
    ".###.",
    "..#..",
]
SLANT_D = [
    "########..",
    "#########.",
    "###...####",
    "###....###",
    "###....###",
    "###....###",
    "###...####",
    "#########.",
    "########..",
]
SLANT_X = [
    "###....###",
    "###....###",
    ".###..###.",
    "..######..",
    "...####...",
    "..######..",
    ".###..###.",
    "###....###",
    "###....###",
]


def blank():
    return [[0] * WIDTH for _ in range(HEIGHT)]


def put(grid, art, left, top, color, slant=0):
    """draws the # pixels of art; color(row) gives each row's index, slant leans it rightward"""
    for r, line in enumerate(art):
        lean = (len(art) - 1 - r) // slant if slant else 0
        for c, ch in enumerate(line):
            if ch == "#":
                grid[top + r][left + c + lean] = color(r)


def outlined(grid):
    """every paper pixel that touches the mark becomes outline"""
    out = [row[:] for row in grid]
    for y in range(HEIGHT):
        for x in range(WIDTH):
            if not grid[y][x] and any(
                0 <= y + dy < HEIGHT and 0 <= x + dx < WIDTH and grid[y + dy][x + dx]
                for dy in (-1, 0, 1)
                for dx in (-1, 0, 1)
            ):
                out[y][x] = 3
    return out


def digits(grid):
    return ["".join(str(v) for v in row) for row in grid]


def logo_d(width, height, stroke):
    """a D built like the logo's letters: straight sides, cut corners, a slot for a counter"""
    rows = []
    for y in range(height):
        edge = min(y, height - 1 - y)
        if edge == 0:
            rows.append("#" * (width - 2) + "..")
        elif edge == 1:
            rows.append("#" * (width - 1) + ".")
        else:
            rows.append("#" * stroke + "." * (width - 2 * stroke) + "#" * stroke)
    return rows


def logo_x(width, height, stroke):
    """an X in the same hand: the arms step inward to a waist, as the logo's Y does"""
    rows = []
    reach = (width - stroke) // 2
    for y in range(height):
        t = abs(y - (height - 1) / 2) / ((height - 1) / 2)
        off = min(reach, int((1 - t) * (reach + 1) * 1.6))
        left = set(range(off, off + stroke))
        right = set(range(width - off - stroke, width - off))
        rows.append("".join("#" if x in left | right else "." for x in range(width)))
    return rows


def gallery():
    width, height, stroke = 7, 14, 2
    fill = {}
    left = 1
    for art in (logo_d(width, height, stroke), logo_x(width, height, stroke)):
        for r, line in enumerate(art):
            for c, ch in enumerate(line):
                if ch == "#":
                    fill[(left + c, 1 + r)] = 1 if r < height // 2 else 2
        left += width + 2  # the two letters' outlines touch, as the logo's letters do
    # one pixel of outline all around and no shadow, like the logo's letters
    near = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
    px = {(x + dx, y + dy): 3 for x, y in fill for dx, dy in near}
    px.update(fill)
    cols = max(x for x, _ in px) + 1
    rows = max(y for _, y in px) + 1
    return ["".join(str(px.get((x, y), 0)) for x in range(cols)) for y in range(rows)]


def ribbon():
    grid = blank()
    for y in range(2, 14):
        notch = min(y - 2, 13 - y, 3)  # the ends are cut like a swallowtail
        for x in range(notch + 1, WIDTH - notch - 1):
            grid[y][x] = 1
    letters = lambda r: 2
    put(grid, BANNER_D, 9, 4, letters)
    put(grid, BANNER_X, 17, 4, letters)
    put(grid, SPARK, 3, 5, letters)
    put(grid, SPARK, 24, 5, letters)
    return digits(outlined(grid))


def wave():
    grid = blank()
    shaded = lambda r: 1 if r < 5 else 2
    put(grid, SLANT_D, 3, 1, shaded, slant=3)
    put(grid, SLANT_X, 17, 1, shaded, slant=3)
    grid = outlined(grid)
    for x in range(1, WIDTH - 1):
        crest = round(12.2 + math.sin(x * 2 * math.pi / 8))
        grid[crest][x] = 1
        for y in range(crest + 1, min(crest + 3, HEIGHT)):
            grid[y][x] = 2
    return digits(grid)


# The first mark; only gwg's test_stamp.py still uses it, through rows().
FIRST_D = [
    "########...",
    "#########..",
    "###...####.",
    "###....###.",
    "###.....###",
    "###.....###",
    "###.....###",
    "###.....###",
    "###....###.",
    "###...####.",
    "#########..",
    "########...",
]
FIRST_X = [
    "###.....###",
    "###.....###",
    ".###...###.",
    "..###.###..",
    "...#####...",
    "....###....",
    "....###....",
    "...#####...",
    "..###.###..",
    ".###...###.",
    "###.....###",
    "###.....###",
]


def rows(top=2, split=5):
    fill = [[0] * WIDTH for _ in range(HEIGHT)]
    for letter, left in ((FIRST_D, 3), (FIRST_X, 17)):
        for r, line in enumerate(letter):
            slant = (len(letter) - 1 - r) // 4  # lean to the right like an italic
            for c, ch in enumerate(line):
                if ch == "#":
                    fill[top + r][left + c + slant] = 1 if r < split else 2
    return digits(outlined(fill))
