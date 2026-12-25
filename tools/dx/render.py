#!/usr/bin/env python3
"""Offline renderer for emulator dumps (VRAM $8000-$9FFF + OAM + IO $FF00-$FF7F).

render.py DUMP OUT.png [--scale N] [--grid] [--nosprites] [--tiles]
"""

import sys
from PIL import Image, ImageDraw

GRAY = [(255, 255, 255), (170, 170, 170), (85, 85, 85), (0, 0, 0)]


class Dump:
    def __init__(self, path):
        b = open(path, "rb").read()
        self.vram, self.oam, self.io = b[:0x2000], b[0x2000:0x20A0], b[0x20A0:0x2120]

    def tile(self, n, obj=False):
        """8x8 list of color indexes for tile n (BG addressing honors LCDC bit 4)"""
        if not obj and not (self.io[0x40] & 0x10) and n < 128:
            n += 256
        return tile_px(self.vram[n * 16 : n * 16 + 16])

    def bgmap(self):
        base = 0x1C00 if self.io[0x40] & 8 else 0x1800
        return [[self.vram[base + y * 32 + x] for x in range(32)] for y in range(32)]


def tile_px(b):
    return [
        [((b[r * 2] >> (7 - c)) & 1) | (((b[r * 2 + 1] >> (7 - c)) & 1) << 1) for c in range(8)]
        for r in range(8)
    ]


def shades(reg):
    return [GRAY[(reg >> (2 * i)) & 3] for i in range(4)]


def render(d, bgcolors=None, objcolors=None, sprites=True, bgtile=None, over_bg=None):
    """bgcolors(tx,ty,tile)->4 RGB; objcolors(i,y,x,tile,attr)->4 RGB (index 0 unused);
    bgtile(tx,ty,tile)->8x8 index rows or None; over_bg: {(x, y): RGB} drawn between the two"""
    img = Image.new("RGB", (160, 144))
    px = img.load()
    io = d.io
    scx, scy = io[0x43], io[0x42]
    m = d.bgmap()
    bgidx = [[0] * 160 for _ in range(144)]

    cache = {}
    for y in range(144):
        for x in range(160):
            mx, my = (x + scx) & 255, (y + scy) & 255
            tx, ty = mx >> 3, my >> 3
            t = m[ty][tx]
            key = (tx, ty)
            if key not in cache:
                tp = (bgtile(tx, ty, t) if bgtile else None) or d.tile(t)
                cache[key] = (tp, bgcolors(tx, ty, t) if bgcolors else shades(io[0x47]))
            tp, pal = cache[key]
            i = tp[my & 7][mx & 7]
            bgidx[y][x] = i
            px[x, y] = pal[i]

    for (x, y), color in (over_bg or {}).items():
        px[x, y] = color

    if sprites and io[0x40] & 2:
        h = 16 if io[0x40] & 4 else 8
        for n in range(39, -1, -1):
            sy, sx, t, a = d.oam[n * 4 : n * 4 + 4]
            if not (0 < sy < 160 and 0 < sx < 168):
                continue
            pal = (
                objcolors(n, sy, sx, t, a)
                if objcolors
                else shades(io[0x49] if a & 0x10 else io[0x48])
            )
            for r in range(h):
                rr = h - 1 - r if a & 0x40 else r
                tt = (t & 0xFE) + (rr >> 3) if h == 16 else t
                row = d.tile(tt, True)[rr & 7]
                for c in range(8):
                    i = row[7 - c if a & 0x20 else c]
                    X, Y = sx - 8 + c, sy - 16 + r
                    if i and 0 <= X < 160 and 0 <= Y < 144 and not (a & 0x80 and bgidx[Y][X]):
                        px[X, Y] = pal[i]

    return img


def with_grid(img, scale):
    big = img.resize((160 * scale, 144 * scale), Image.NEAREST)
    out = Image.new("RGB", (big.width + 14, big.height + 12), (30, 30, 36))
    out.paste(big, (14, 12))

    dr = ImageDraw.Draw(out)
    for x in range(21):
        dr.line(
            [(14 + x * 8 * scale, 12), (14 + x * 8 * scale, out.height)],
            fill=(255, 0, 255) if x % 5 == 0 else (120, 200, 255),
            width=1,
        )
    for y in range(19):
        dr.line(
            [(14, 12 + y * 8 * scale), (out.width, 12 + y * 8 * scale)],
            fill=(255, 0, 255) if y % 5 == 0 else (120, 200, 255),
            width=1,
        )
    for x in range(20):
        dr.text((14 + x * 8 * scale + 2, 0), "%d" % x, fill=(255, 255, 160))
    for y in range(18):
        dr.text((0, 12 + y * 8 * scale + 2), "%d" % y, fill=(255, 255, 160))
    return out


def tilesheet(d, scale=2):
    img = Image.new("RGB", (16 * 9 + 1, 24 * 9 + 1), (255, 0, 255))
    px = img.load()
    for n in range(384):
        tp = tile_px(d.vram[n * 16 : n * 16 + 16])
        for r in range(8):
            for c in range(8):
                px[1 + (n % 16) * 9 + c, 1 + (n // 16) * 9 + r] = GRAY[tp[r][c]]

    return img.resize((img.width * scale, img.height * scale), Image.NEAREST)


if __name__ == "__main__":
    a = sys.argv[1:]
    d = Dump(a[0])
    scale = int(a[a.index("--scale") + 1]) if "--scale" in a else 3
    if "--tiles" in a:
        tilesheet(d, scale).save(a[1])
    else:
        img = render(d, sprites="--nosprites" not in a)
        (
            with_grid(img, scale)
            if "--grid" in a
            else img.resize((160 * scale, 144 * scale), Image.NEAREST)
        ).save(a[1])
