"""The Super Game Boy coloring that Game & Watch Gallery carries for every screen, decoded from the
ROM, and an offline renderer that shows a snapshot the way a Super Game Boy would."""

import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.join(HERE, "..", "tools", "dx"), os.path.join(HERE, "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)

PAL_SET_TABLE = 0x0DF9  # bank 0, 6 bytes per state: four palette ids, attribute file, border
PALETTES = (0x02, 0x55F5)  # LZ stream: 88 palettes of 4 colors (15-bit)
ATTRIBUTE_FILES = (0x02, 0x5796)  # LZ stream: 90 bytes per file, 18 rows x 5 bytes, 2 bits per cell
SHADOW_TABLE = 0x7A2A  # bank $0B, 3 bytes per state: BGP, OBP0, OBP1 as the game starts the state
SGB_OBP0 = {5: 0xE0}  # 05:4611 sets OBP0 to $E0 for Fire Modern when [$C700] says Super Game Boy


def shades(reg):
    """what a palette register does to color indexes 0-3"""
    return [reg >> (2 * i) & 3 for i in range(4)]


class Sgb:
    def __init__(self, rom):
        self.rom = rom
        pal = rom.lz(*PALETTES)
        self.atf = rom.lz(*ATTRIBUTE_FILES)
        self.system = [
            [pal[8 * n + 2 * k] | pal[8 * n + 2 * k + 1] << 8 for k in range(4)]
            for n in range(len(pal) // 8)
        ]

    def entry(self, state):
        """-> (the four palette ids, attribute file number, border number)"""
        row = [self.rom.u8(0, PAL_SET_TABLE + 6 * state + k) for k in range(6)]
        return row[:4], row[4], row[5]

    def palettes(self, state):
        """The four palettes PAL_SET gives the state. Color 0 is one color shared by all four: the
        hardware takes it from palette 0, and the game never sends another palette command."""
        ids = self.entry(state)[0]
        pals = [list(self.system[i]) for i in ids]
        for p in pals:
            p[0] = pals[0][0]
        return pals

    def attributes(self, state):
        """-> 18 rows x 20 columns of palette numbers, by screen position"""
        base = self.entry(state)[1] * 90
        return [
            [self.atf[base + y * 5 + x // 4] >> (6 - 2 * (x % 4)) & 3 for x in range(20)]
            for y in range(18)
        ]

    def registers(self, state):
        """-> (BGP, OBP0, OBP1) the game runs the state with on a Super Game Boy"""
        bgp, obp0, obp1 = (self.rom.u8(0x0B, SHADOW_TABLE + 3 * state + k) for k in range(3))
        return bgp, SGB_OBP0.get(state, obp0), obp1


def bg_pixels(frame):
    """-> 160 x 144 of (color index, kind, map x, map y, tile, row, column): where each pixel of the
    background and window comes from. kind 0 is the background map, kind 1 the window map; row and
    column are in the tile."""
    io = frame.io
    lcdc = io[0x40]
    if not lcdc & 1:
        return [[(0, 0, 0, 0, 0, 0, 0)] * 160 for _ in range(144)]

    scx, scy, wy, wx = io[0x43], io[0x42], io[0x4A], io[0x4B] - 7
    window = None
    if lcdc & 0x20:
        base = 0x1C00 if lcdc & 0x40 else 0x1800
        window = [[frame.vram[base + y * 32 + x] for x in range(32)] for y in range(32)]
    bgmap = frame.bgmap()

    def pixel(kind, m, px, py):
        t = m[py >> 3][px >> 3]
        return (frame.tile(t)[py & 7][px & 7], kind, px >> 3, py >> 3, t, py & 7, px & 7)

    return [
        [
            pixel(1, window, x - wx, y - wy)
            if window and y >= wy and x >= wx
            else pixel(0, bgmap, (x + scx) & 255, (y + scy) & 255)
            for x in range(160)
        ]
        for y in range(144)
    ]


def bg_indices(frame):
    """160 x 144 color indexes of the background (and window) of a dump"""
    return [[p[0] for p in row] for row in bg_pixels(frame)]


def sprite_pixels(frame):
    """-> [(x, y, index, obp, behind, tile)] of the sprites a plain Game Boy draws: at most 10 per
    line, the lower X in front (then the lower OAM number)"""
    return [p[:6] for p in drawn_sprites(frame)]


def drawn_sprites(frame, tiles=None, cgb=False):
    """-> [(x, y, index, obp, behind, tile, OAM number)], as sprite_pixels. tiles: {OAM number:
    8x8 indexes} to draw instead of the frame's own pixels (re-indexed tiles keep which pixels are
    transparent). cgb: overlapping sprites stack by OAM number alone, as in Game Boy Color mode"""
    io = frame.io
    if not io[0x40] & 2:
        return []
    if io[0x40] & 4:
        raise ValueError("8x16 sprites: this game only uses 8x8")

    sprites = []
    for n in range(40):
        sy, sx, t, a = frame.oam[n * 4 : n * 4 + 4]
        if 0 < sy < 160 and 0 < sx < 168:
            sprites.append((n, sx - 8, sy - 16, t, a))

    per_line = {}
    for n, x, y, t, a in sprites:
        rows = [y + r for r in range(8) if 0 <= y + r < 144]
        for line in rows:
            per_line.setdefault(line, []).append(n)
    allowed = {line: set(ns[:10]) for line, ns in per_line.items()}

    pixels = {}
    order = (lambda s: -s[0]) if cgb else (lambda s: (-s[1], -s[0]))  # later ones end on top
    for n, x, y, t, a in sorted(sprites, key=order):
        tile = (tiles or {}).get(n) or frame.tile(t, True)
        for r in range(8):
            if not 0 <= y + r < 144 or n not in allowed[y + r]:
                continue
            for c in range(8):
                if not 0 <= x + c < 160:
                    continue
                i = tile[7 - r if a & 0x40 else r][7 - c if a & 0x20 else c]
                if i:
                    pixels[(x + c, y + r)] = (i, a >> 4 & 1, a >> 7 & 1, t, n)

    return [(x, y) + v for (x, y), v in pixels.items()]


def render(sgb, state, frame):
    """-> 160 x 144 list of 15-bit colors, as a Super Game Boy shows the frame: every pixel takes
    the palette of the 8 x 8 screen cell it lies in, after the game's palette registers"""
    pals, attrs = sgb.palettes(state), sgb.attributes(state)
    bgp, obp0, obp1 = (shades(r) for r in sgb.registers(state))
    idx = bg_indices(frame)
    out = [[pals[attrs[y >> 3][x >> 3]][bgp[idx[y][x]]] for x in range(160)] for y in range(144)]
    for x, y, i, obp, behind, _ in sprite_pixels(frame):
        if behind and idx[y][x]:
            continue
        out[y][x] = pals[attrs[y >> 3][x >> 3]][(obp1 if obp else obp0)[i]]
    return out


def to_image(colors):
    from PIL import Image

    img = Image.new("RGB", (len(colors[0]), len(colors)))
    img.putdata(
        [
            tuple((v << 3 | v >> 2) for v in (c & 31, c >> 5 & 31, c >> 10 & 31))
            for row in colors
            for c in row
        ]
    )
    return img
