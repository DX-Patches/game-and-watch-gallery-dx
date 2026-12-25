"""The screen a Game Boy Color only patch shows on anything else: a few lines of text.

data(lines) gives the assembly data that lockout.inc needs, picture(lines) the screen as rows
of 0 (paper) and 1 (ink) for a test to compare a screenshot with. A line holds at most 20
characters and is centered; an empty string leaves a row blank.
"""

COLUMNS, ROWS = 20, 18

# 5 x 7 pixels each, drawn one pixel in from the left of an 8 x 8 cell
GLYPHS = {
    "A": ".###. #...# #...# ##### #...# #...# #...#",
    "B": "####. #...# #...# ####. #...# #...# ####.",
    "C": ".###. #...# #.... #.... #.... #...# .###.",
    "D": "####. #...# #...# #...# #...# #...# ####.",
    "E": "##### #.... #.... ####. #.... #.... #####",
    "F": "##### #.... #.... ####. #.... #.... #....",
    "G": ".###. #...# #.... #.### #...# #...# .###.",
    "H": "#...# #...# #...# ##### #...# #...# #...#",
    "I": ".###. ..#.. ..#.. ..#.. ..#.. ..#.. .###.",
    "J": "..### ...#. ...#. ...#. ...#. #..#. .##..",
    "K": "#...# #..#. #.#.. ##... #.#.. #..#. #...#",
    "L": "#.... #.... #.... #.... #.... #.... #####",
    "M": "#...# ##.## #.#.# #.#.# #...# #...# #...#",
    "N": "#...# ##..# #.#.# #..## #...# #...# #...#",
    "O": ".###. #...# #...# #...# #...# #...# .###.",
    "P": "####. #...# #...# ####. #.... #.... #....",
    "Q": ".###. #...# #...# #...# #.#.# #..#. .##.#",
    "R": "####. #...# #...# ####. #.#.. #..#. #...#",
    "S": ".#### #.... #.... .###. ....# ....# ####.",
    "T": "##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..",
    "U": "#...# #...# #...# #...# #...# #...# .###.",
    "V": "#...# #...# #...# #...# #...# .#.#. ..#..",
    "W": "#...# #...# #...# #.#.# #.#.# ##.## #...#",
    "X": "#...# #...# .#.#. ..#.. .#.#. #...# #...#",
    "Y": "#...# #...# .#.#. ..#.. ..#.. ..#.. ..#..",
    "Z": "##### ....# ...#. ..#.. .#... #.... #####",
    "&": ".##.. #..#. #.#.. .#... #.#.# #..#. .##.#",
    ".": "..... ..... ..... ..... ..... .##.. .##..",
    # sits high in the cell, like the apostrophes in the games' own titles
    "'": "..##. ..##. ...#. ..#.. ..... ..... .....",
}


def glyph(ch):
    """-> the 8 bytes of a character's tile, one bit per pixel"""
    rows = GLYPHS[ch].split()
    return [int(row.replace("#", "1").replace(".", "0"), 2) << 2 for row in rows] + [0]


def layout(lines):
    """-> (tiles, rows): the different tiles used, and per line 20 tile numbers (0 = blank,
    n = the n-th tile)"""
    tiles, rows = [], []
    for line in lines:
        if len(line) > COLUMNS:
            raise ValueError("%r is longer than %d characters" % (line, COLUMNS))
        row = [0] * COLUMNS
        for i, ch in enumerate(line):
            if ch != " ":
                if glyph(ch) not in tiles:
                    tiles.append(glyph(ch))
                row[(COLUMNS - len(line)) // 2 + i] = tiles.index(glyph(ch)) + 1
        rows.append(row)
    return tiles, rows


def top(lines):
    return (ROWS - len(lines)) // 2


def data(lines):
    tiles, rows = layout(lines)
    text = "DEF LOCKOUT_TILES EQU %d\n" % len(tiles)
    text += "DEF LOCKOUT_ROWS EQU %d\n" % len(rows)
    text += "DEF LOCKOUT_TOP EQU %d\n\n" % top(lines)
    text += "LockoutTiles:\n"
    for tile in tiles:
        text += "    db %s\n" % ", ".join("$%02X" % b for b in tile)
    text += "\nLockoutMap:\n"
    for row in rows:
        text += "    db %s\n" % ", ".join("%d" % n for n in row)
    return text


def picture(lines):
    tiles, rows = layout(lines)
    blank = [0] * 8
    out = [[0] * (COLUMNS * 8) for _ in range(ROWS * 8)]
    for r, row in enumerate(rows):
        for c, n in enumerate(row):
            for y, byte in enumerate(tiles[n - 1] if n else blank):
                for x in range(8):
                    out[(top(lines) + r) * 8 + y][c * 8 + x] = byte >> (7 - x) & 1
    return out
