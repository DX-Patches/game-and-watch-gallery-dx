"""CGB palette helpers: color parsing, fade tables."""


def rgb555(c):
    """'#rrggbb' or (r,g,b) 0-255 -> 15-bit CGB color"""
    if isinstance(c, str):
        c = c.lstrip("#")
        c = tuple(int(c[i : i + 2], 16) for i in (0, 2, 4))
    r, g, b = (v >> 3 for v in c)
    return r | g << 5 | b << 10


def rgb888(v):
    """15-bit CGB color -> (r,g,b) 0-255, plain 5->8 bit expansion"""
    return tuple(((v >> s) & 31) * 255 // 31 for s in (0, 5, 10))


def fade(v, toward_white, level):
    """one color at fade level 0..3"""
    out = 0
    for s in (0, 5, 10):
        c = (v >> s) & 31
        c = c + ((31 - c) * level + 1) // 3 if toward_white else (c * (3 - level) + 1) // 3
        out |= c << s
    return out


# order matches the BGP values the game's fade routines produce: E4 90 40 00 F9 FE FF
FADE_STEPS = [(True, 0), (True, 1), (True, 2), (True, 3), (False, 1), (False, 2), (False, 3)]
FADE_BGP = [0xE4, 0x90, 0x40, 0x00, 0xF9, 0xFE, 0xFF]


def palette_set_bytes(bg, obj):
    """bg, obj: 8 palettes x 4 colors (15-bit). Returns 7 fade states x (64 BG + 64 OBJ bytes)."""
    out = bytearray()
    for white, level in FADE_STEPS:
        for pals in (bg, obj):
            for p in pals:
                for c in p:
                    v = fade(c, white, level)
                    out += bytes((v & 255, v >> 8))
    return bytes(out)
