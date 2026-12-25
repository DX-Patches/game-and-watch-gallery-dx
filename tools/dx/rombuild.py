"""Pieces every game's build script needs: checksums, the tilemap RLE, tile data, db lines."""


def fix_checksums(rom):
    x = 0
    for i in range(0x134, 0x14D):
        x = (x - rom[i] - 1) & 0xFF
    rom[0x14D] = x
    rom[0x14E:0x150] = bytes(2)
    rom[0x14E:0x150] = (sum(rom) & 0xFFFF).to_bytes(2, "big")


def rle(data):
    """the game's tilemap format: n,value = run of n; $80|n + n bytes = literal; 0 = end"""
    out = bytearray()
    i = 0
    lit = bytearray()

    def flush():
        nonlocal lit
        while lit:
            out.append(0x80 | min(len(lit), 127))
            out.extend(lit[:127])
            lit = lit[127:]

    while i < len(data):
        j = i
        while j < len(data) and data[j] == data[i] and j - i < 127:
            j += 1
        if j - i >= 3:
            flush()
            out += bytes((j - i, data[i]))
            i = j
        else:
            lit.append(data[i])
            i += 1
    flush()
    out.append(0)
    return bytes(out)


def tile_bytes(px):
    out = bytearray()
    for row in px:
        out.append(sum(((v & 1) << (7 - c)) for c, v in enumerate(row)))
        out.append(sum(((v >> 1) << (7 - c)) for c, v in enumerate(row)))
    return bytes(out)


def db(data):
    return "".join(
        "    db " + ",".join("$%02X" % b for b in data[k : k + 16]) + "\n"
        for k in range(0, len(data), 16)
    )
