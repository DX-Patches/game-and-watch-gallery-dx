"""Static decoders for Game & Watch Gallery's graphics data: what each state loads, and the
metasprite frames each group draws."""

STATES = 58
NAMES = (
    [
        "boot0", "boot1", "title", "select",
        "fire_c", "fire_m", "manhole_c", "manhole_m",
        "octopus_c", "octopus_m", "oil_c", "gallery",
        "oil_m", "welcome", "castle", "castle_link",
        "fire_mode", "fire_mode_sgb", "manhole_mode", "manhole_mode_sgb",
        "octopus_mode", "octopus_mode_sgb", "oil_mode", "oil_mode_sgb",
    ]
    + [
        "page_" + n
        for n in (
            "ball parachute judge fire_attack flag_man octopus manhole mario_bros vermin chef "
            "helmet cement_factory fire turtle_bridge lion boxing"
        ).split()
    ]
    + [
        "ending", "save_prompt", "rank_manhole", "rank_fire",
        "rank_octopus", "rank_oil", "rank_all_four", "secret",
    ]
    + ["hint_%d" % n for n in range(8)]
    + ["bgm_mute", "all_eight"]
)
assert len(NAMES) == STATES
# the pause bar (map rows 18-21 shown through a raster split) is drawn here
GAME_STATES = (4, 5, 6, 7, 8, 9, 10, 12)
SHADOW_LCDC = {3: 0xE3}  # every other state runs with $83: BG tiles from $8800, map $9800
WIDE_STATES = (3,)  # Game Select scrolls through a 32-cell-wide map
REST_SCX = {3: 0x30}  # ...and rests at 48, bouncing 2-4 pixels when Left or Right is pressed
# Game Select's init copies these map cells to the window map at $9C00
WINDOW_COPY = {3: (0x9A26, 32)}
TILE_TABLE, MAP_TABLE = 0x783E, 0x7AD8  # bank $0B, indexed by state
GROUP_TABLE, GROUPS = 0x1A7B, 19  # bank 0: {ptr16, bank} per group
BLOCK_TABLES = 0x1AED  # bank 0: {ptr16, bank} per table of map blocks, which 00:1AB4 draws


def off(bank, addr):
    """file offset of a CPU address; bank 0 selects bank 1 when mapped at $4000"""
    return addr if addr < 0x4000 else (bank or 1) * 0x4000 + addr - 0x4000


class Rom:
    def __init__(self, data):
        self.data = bytes(data)

    def u8(self, bank, addr):
        return self.data[off(bank, addr)]

    def u16(self, bank, addr):
        return self.u8(bank, addr) | self.u8(bank, addr + 1) << 8

    def lz(self, bank, src):
        """Python port of the decompressor at 00:1B26: LZSS, 12-bit offset and 4-bit length per
        match; a match reaching before the start of the output yields zeros"""
        p = off(bank, src)
        d = self.data
        size = d[p] | d[p + 1] << 8
        p += 2
        out = bytearray()
        flags = bits = 0

        while len(out) < size:
            if bits == 0:
                flags = d[p]
                p += 1
                bits = 8
            bits -= 1
            literal = flags & 1
            flags >>= 1
            if literal:
                out.append(d[p])
                p += 1
                continue

            c, b = d[p], d[p + 1]
            p += 2
            length = (c & 0x0F) + 3
            dist = (b << 8 | c) >> 4
            if dist > len(out):
                zeros = min((dist - len(out)) & 0xFF or 256, length)
                out += bytes(zeros)
                length -= zeros
                for i in range(length):
                    out.append(out[i])
            else:
                for i in range(length):
                    out.append(out[len(out) - dist])

        return bytes(out[:size])

    # --- what a state loads (generic loader 0b:7766) ---
    def tile_loads(self, state):
        """-> [(dst, bytes)] in load order"""
        p = self.u16(0x0B, TILE_TABLE + 2 * state)
        loads = []
        while self.u16(0x0B, p) != 0xFFFF:
            src, bank, dst, length = (
                self.u16(0x0B, p),
                self.u8(0x0B, p + 2),
                self.u16(0x0B, p + 3),
                self.u16(0x0B, p + 5),
            )
            if length & 0x8000:
                data = self.lz(bank, src)
            else:
                data = self.data[off(bank, src) : off(bank, src) + length]
            loads.append((dst, data))
            p += 7

        return loads

    def map_loads(self, state):
        """-> [(dst, width, height, tile bytes)] in load order"""
        p = self.u16(0x0B, MAP_TABLE + 2 * state)
        loads = []
        while self.u16(0x0B, p) != 0xFFFF:
            src, bank, dst = self.u16(0x0B, p), self.u8(0x0B, p + 2), self.u16(0x0B, p + 3)
            w, h = self.u8(0x0B, p + 5), self.u8(0x0B, p + 6)
            n = (w & 0x7F) * h
            data = (
                self.lz(bank, src) if w & 0x80 else self.data[off(bank, src) : off(bank, src) + n]
            )
            loads.append((dst, w & 0x7F, h, data[:n]))
            p += 7
        return loads

    def vram_after_load(self, state):
        """VRAM $8000-$9FFF as 0b:7766 leaves it for this state (the state's own init comes
        later)"""
        vram = bytearray(0x2000)
        for dst, data in self.tile_loads(state):
            vram[dst - 0x8000 : dst - 0x8000 + len(data)] = data
        for dst, w, h, data in self.map_loads(state):
            for row in range(h):
                a = dst - 0x8000 + row * 32
                vram[a : a + w] = data[row * w : (row + 1) * w]
        return bytes(vram)

    # --- metasprites ---
    def group_frames(self):
        """-> {group: (bank, pointer table address, [frame data address, ...])}. A pointer table
        ends at the next table in its bank, at its own frame data, or at the first pointer that
        does not lead to a well-formed frame (the table is followed by other pointer tables)."""
        tables = [
            (self.u16(0, GROUP_TABLE + 3 * g), self.u8(0, GROUP_TABLE + 3 * g + 2))
            for g in range(GROUPS)
        ]

        out = {}
        for g, (table, bank) in enumerate(tables):
            end = min([t for t, b in tables if b == bank and t > table], default=0x8000)
            frames = []
            while table + 2 * len(frames) < end:
                w = self.u16(bank, table + 2 * len(frames))
                if not self.well_formed(bank, w):
                    break
                if w > table:
                    end = min(end, w)
                frames.append(w)
            out[g] = (bank, table, frames)

        return out

    def well_formed(self, bank, addr):
        """a frame ends in $80 within 40 entries, and its attributes use only bits 4-7 (the
        low bits are unused on a plain Game Boy, which is what makes room for CGB palettes)"""
        if not 0x4000 <= addr < 0x8000 and bank:
            return False
        for _ in range(41):
            if self.u8(bank, addr) == 0x80:
                return True
            if self.u8(bank, addr + 3) & 0x0F:
                return False
            addr += 4
        return False

    def frame_entries(self, bank, addr):
        """-> addresses of the 4-byte {dy, dx, tile, attr} entries of one metasprite frame"""
        entries = []
        while self.u8(bank, addr) != 0x80:
            entries.append(addr)
            addr += 4
            if len(entries) > 40:
                raise ValueError("unterminated frame %02X:%04X" % (bank, addr))
        return entries
