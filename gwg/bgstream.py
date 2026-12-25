"""Background tiles a game screen animates by streaming new tile data from ROM tables into VRAM
bank 0 while it runs. A bank-1 copy of such a tile would go stale, and one palette per cell is too
coarse when a figure and the scenery around it share color indexes. So the tile data is re-indexed
in the ROM itself: in the table the game streams from, and in the state's tile set, whose load
shows the first look (the state's record then points at an uncompressed copy).

    table = bgstream.descriptors(rom, 0x01, 0x6F36, {0x9500, 0x9520})
    changes = bgstream.table_changes(table, images)
    changes.update(bgstream.tileset_copy(rom, state, images, range(0x50, 0x54), 0x1F, 0x4000))

`images` maps the original 16 bytes of a tile image to its re-indexed 16 bytes. The design shows
the same images to the design model with patch_frames(), so the model checks what the ROM shows.
"""

import copy

import romdata

DESCRIPTOR = 36  # $20, 1, destination (2), then 32 bytes: two tiles


def pixels(data):
    """16 bytes of a tile -> 8x8 color indexes"""
    bit = lambda b, x: (b >> (7 - x)) & 1
    return [[bit(data[2 * y], x) | bit(data[2 * y + 1], x) << 1 for x in range(8)] for y in range(8)]


def tile_data(px):
    """8x8 color indexes -> 16 bytes"""
    out = bytearray()
    for row in px:
        out.append(sum((v & 1) << (7 - x) for x, v in enumerate(row)))
        out.append(sum((v >> 1) << (7 - x) for x, v in enumerate(row)))
    return bytes(out)


def descriptors(rom, bank, start, destinations):
    """-> [(file offset of the 32 bytes, destination, 32 bytes)]: the run of descriptors from
    (bank, start) that copy 32 bytes to one of `destinations` (the game's writer 00:1AB4)"""
    out = []
    a = start
    while rom.u8(bank, a) == 0x20 and rom.u16(bank, a + 2) in destinations:
        data = bytes(rom.u8(bank, a + 4 + k) for k in range(32))
        out.append((romdata.off(bank, a + 4), rom.u16(bank, a + 2), data))
        a += DESCRIPTOR
    if not out:
        raise ValueError("no descriptor to %s at %02X:%04X" % (sorted(destinations), bank, start))
    return out


def table_changes(table, images):
    """-> {file offset: byte}: the tiles of every descriptor replaced by their re-indexed images"""
    changes = {}
    for offset, _, data in table:
        for half in (0, 16):
            old = data[half : half + 16]
            if old not in images:
                raise ValueError("offset %X holds a tile with no re-indexed image" % (offset + half))
            changes.update({offset + half + k: b for k, b in enumerate(images[old])})
    return changes


def tileset_copy(rom, state, images, tiles, bank, address):
    """-> {file offset: byte}: an uncompressed copy, at (bank, address), of the state's one tile set
    with the background tiles `tiles` re-indexed, and the state's record pointing at it"""
    record = rom.u16(0x0B, romdata.TILE_TABLE + 2 * state)
    loads = rom.tile_loads(state)
    if len(loads) != 1:
        raise ValueError("state %d loads %d tile sets; one is supported" % (state, len(loads)))
    dst, data = loads[0]
    data = bytearray(data)
    if address < 0x4000 or address + len(data) > 0x8000:
        raise ValueError("%d bytes do not fit at %02X:%04X" % (len(data), bank, address))
    for n in tiles:
        at = (0x9000 + n * 16 if n < 128 else 0x8000 + n * 16) - dst
        old = bytes(data[at : at + 16])
        if old not in images:
            raise ValueError("state %d loads tile %02X with no re-indexed image" % (state, n))
        data[at : at + 16] = images[old]

    changes = {romdata.off(bank, address + k): b for k, b in enumerate(data)}
    # source, bank, destination, length (bit 15 clear: not compressed)
    size = len(data)
    fields = (address & 255, address >> 8, bank, dst & 255, dst >> 8, size & 255, size >> 8)
    changes.update({romdata.off(0x0B, record + k): b for k, b in enumerate(fields)})
    return changes


def patch_frames(frames, images, tiles):
    """copies of frames whose background tiles `tiles` show their re-indexed images (frames
    dumped from a built ROM show them already)"""
    done = set(images.values())
    out = []
    for f in frames:
        g = copy.copy(f)
        g.__dict__.pop("cache", None)
        vram = bytearray(f.vram)
        for n in tiles:
            at = 0x1000 + n * 16 if n < 128 else n * 16
            old = bytes(vram[at : at + 16])
            if old in done and old not in images:
                continue
            if old not in images:
                raise ValueError("a frame shows tile %02X as an image the table does not hold" % n)
            vram[at : at + 16] = images[old]
        g.vram = bytes(vram)
        out.append(g)

    return out
