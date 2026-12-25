"""Record what each state can show, by playing the original game in PyBoy.

usage: survey.py ROM OUTDIR menus|games|states|credits|pieces
  menus   title, Game Select and every mode select, cursor moved around
  games   every game in Classic and Modern, random input (game over leads to the exhibit pages)
  states  every other state, forced (states 3, 7, 12, 15 hang when forced; 3, 7 and 12 are reached
          by menus/games, 15 by credits)
  credits state 15 alone (the staff credits and the cast roll), both ways in
  pieces  Fire Modern's carriage as it rocks when a Toad lands, which random play rarely shows

Samples are taken at 00:0416, right after the VBlank queue flush, when VRAM and OAM are exactly
what is displayed until the next VBlank. A snapshot is saved whenever a map cell shows a tile, a
tile number gets other pixels, or a sprite tile/attribute appears for the first time in that state.
Snapshots <state>_<n>.bin hold VRAM, OAM and I/O in the layout tools/dx/render.py reads;
OUTDIR/info.json lists per state the shadow LCDC, scroll values, sprite counts seen and
behind_pixels: {"x,y": 16 hex digits}: per map cell, the pixels (row by row, bit 7 = left) that an
opaque pixel of a sprite with attribute bit 7 (behind the background) ever covered, plus those of
sprites that could have got bit 7 (see CAN_GO_BEHIND).
"""

import collections, json, os, pickle, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from session import *

DRAW_BODY, DRAW_END, HANDLER_END = 0x1A4E, 0x1A7A, 0x0446
# Return addresses of the calls to the draw routine that first store a flip mask in [$FF9B]; the
# mask can be $80 (behind the background): 08:46C4 Octopus Classic, 05:5007 Fire Modern, 09:5555
# Octopus Modern, 05:6B3C Manhole Modern, 0E:4320 Oil Panic Classic.
CAN_GO_BEHIND = {0x46C4, 0x5007, 0x5555, 0x6B3C, 0x4320}
# 0f:42A1 ORs $80 into sprites with Y in this band
OIL_MODERN, OIL_MODERN_BAND = 12, range(0x50, 0x60)
MAX_SNAPSHOTS = 250
SETTLE_FRAMES = 4


class Bucket:
    def __init__(self):
        self.cells = set()
        self.tiles = collections.defaultdict(set)
        self.sprites = set()
        self.shots = 0
        self.frames = 0
        self.max_sprites = 0
        self.lcdc = collections.Counter()
        self.scroll = collections.Counter()


class Survey:
    def __init__(self, rom, outdir):
        self.rom, self.outdir = rom, outdir
        self.only = None  # a set of states: sample only these
        self.path = os.path.join(outdir, "survey.pkl")
        self.buckets = (
            pickle.load(open(self.path, "rb"))
            if os.path.exists(self.path)
            else collections.defaultdict(Bucket)
        )
        self.behind_path = os.path.join(outdir, "behind.pkl")
        self.behind = (
            pickle.load(open(self.behind_path, "rb"))
            if os.path.exists(self.behind_path)
            else collections.defaultdict(dict)
        )

    def start(self):
        r = Run(self.rom, cgb=False)
        r.settled = 0
        r.last_state = None
        r.pb.hook_register(0, AFTER_FLUSH, lambda _: self.sample(r), None)
        r.site = None
        r.pb.hook_register(0, DRAW_BODY, lambda _: self.draw_begin(r), None)
        r.pb.hook_register(0, DRAW_END, lambda _: self.draw_end(r), None)
        r.pb.hook_register(0, HANDLER_END, lambda _: self.handler_end(r), None)
        return r

    def cover(self, r, state, y, x, tile, attr):
        """records the map pixels that an opaque pixel of this sprite covers"""
        if self.only is not None and state not in self.only:
            return
        data = r.m[0x8000 + tile * 16 : 0x8010 + tile * 16]
        cells = self.behind[state]
        for row in range(8):
            lo, hi = data[row * 2], data[row * 2 + 1]
            Y = y - 16 + (7 - row if attr & 0x40 else row)
            for col in range(8):
                if not (lo | hi) >> (7 - col) & 1:
                    continue
                X = x - 8 + (7 - col if attr & 0x20 else col)
                if 0 <= X < 160 and 0 <= Y < 144:
                    mx, my = (X + r.m[0xFF93]) & 255, (Y + r.m[0xFF91]) & 255
                    cells[(mx >> 3, my >> 3)] = (
                        cells.get((mx >> 3, my >> 3), 0) | 1 << (63 - ((my & 7) * 8 + (mx & 7)))
                    )

    def draw_begin(self, r):
        sp = r.pb.register_file.SP
        r.site = r.m[0xFF99] if (r.m[sp] | r.m[sp + 1] << 8) in CAN_GO_BEHIND else None

    def draw_end(self, r):
        if r.site is None:
            return
        for a in range(0xC000 + r.site, 0xC000 + r.m[0xFF99], 4):
            self.cover(r, r.m[STATE], *r.m[a : a + 4])
        r.site = None

    def handler_end(self, r):
        if r.m[STATE] != OIL_MODERN:
            return
        for a in range(0xC000, 0xC0A0, 4):
            if r.m[a] in OIL_MODERN_BAND:
                self.cover(r, OIL_MODERN, *r.m[a : a + 4])

    def sample(self, r):
        m = r.m
        state = m[STATE]
        if state != r.last_state or m[STATE_CHANGE] or not m[0xFF40] & 0x80:
            r.last_state = state
            r.settled = 0
            return

        r.settled += 1
        if r.settled < SETTLE_FRAMES or self.only is not None and state not in self.only:
            return

        b = self.buckets[state]
        b.frames += 1
        vram = bytes(m[0x8000:0xA000])
        oam = bytes(m[0xFE00:0xFEA0])
        new = False

        for base in (0x1800, 0x1C00):
            for i, t in enumerate(vram[base : base + 0x240]):
                if (base, i, t) not in b.cells:
                    b.cells.add((base, i, t))
                    new = True

        for n in range(384):
            px = vram[n * 16 : n * 16 + 16]
            if px not in b.tiles[n]:
                b.tiles[n].add(px)
                new = new or len(b.tiles[n]) > 1 or b.frames == 1

        shown = 0
        for i in range(40):
            y, x, t, a = oam[i * 4 : i * 4 + 4]
            if 0 < y < 160 and 0 < x < 168:
                shown += 1
                if a & 0x80:
                    self.cover(r, state, y, x, t, a)
                if (t, a & 0xF0) not in b.sprites:
                    b.sprites.add((t, a & 0xF0))
                    new = True

        b.max_sprites = max(b.max_sprites, shown)
        b.lcdc[m[0xC0A2]] += 1
        b.scroll[(m[0xFF42], m[0xFF4A], m[0xFF4B], m[0xFF45])] += 1

        if new and b.shots < MAX_SNAPSHOTS:
            open(os.path.join(self.outdir, "%02d_%03d.bin" % (state, b.shots)), "wb").write(
                vram + oam + bytes(m[0xFF00:0xFF80])
            )
            b.shots += 1

    def save(self):
        pickle.dump(self.buckets, open(self.path, "wb"))
        pickle.dump(self.behind, open(self.behind_path, "wb"))

        info = {}
        for state, b in sorted(self.buckets.items()):
            info[state] = {
                "frames": b.frames,
                "snapshots": b.shots,
                "max_sprites": b.max_sprites,
                "lcdc_shadow": {"%02X" % k: v for k, v in b.lcdc.items()},
                "scy_wy_wx_lyc": {"%02X/%02X/%02X/%02X" % k: v for k, v in b.scroll.items()},
                "behind_pixels": {
                    "%d,%d" % c: "%016X" % v for c, v in sorted(self.behind[state].items())
                },
            }
            print(
                "state %2d: frames %5d snapshots %3d max sprites %2d lcdc %s"
                % (state, b.frames, b.shots, b.max_sprites, info[state]["lcdc_shadow"])
            )

        json.dump(info, open(os.path.join(self.outdir, "info.json"), "w"), indent=1)


def menus(sv):
    r = sv.start()
    r.tick(2600)  # the title, then its demo (Manhole Modern)
    tap(r, "start", 200)
    tap(r, "left", 30)
    tap(r, "a", 320)
    for b in ["down"] * 5 + ["up"] * 5:
        tap(r, b, 60)
    r.pb.stop(save=False)

    for game in GAMES:
        r = sv.start()
        to_game_select(r)
        for _ in range(GAMES[game]):
            tap(r, "down", 30)
        tap(r, "a", 250)
        for b in ("right", "left", "down", "up", "down", "right", "right", "left", "left", "up"):
            tap(r, b, 45)
        r.tick(300)
        r.pb.stop(save=False)


def games(sv, frames=9000):
    for game in GAMES:
        for modern in (False, True):
            for seed in (1, 2):
                r = sv.start()
                start_game(r, game, modern, game_b=seed == 2)
                random_play(
                    r, frames, seed=seed + 10 * modern + 100 * GAMES[game], each=retry_and_pause
                )
                r.pb.stop(save=False)


def states(sv):
    for n in [11, 13, 14] + list(range(24, 58)):
        r = sv.start()
        force_state(r, n, 600)
        r.pb.stop(save=False)


def credits(sv, frames=22000, seeds=2):
    """State 15 alone, both ways in: the forced ending runs on into the staff credits, and the cast
    roll follows rank_all_four (state 46) and A. Each way runs once without input through the end
    screen, then once per seed with random presses until a press leaves."""
    sv.only = {15}

    def enter(r, cast, run):
        if not cast:
            force_state(r, 40, run)
            return
        force_state(r, 46, 200)
        while r.m[STATE] == 46:
            tap(r, "a", 60)
        r.tick(run)

    for cast in (False, True):
        r = sv.start()
        enter(r, cast, frames)
        r.pb.stop(save=False)
        for seed in range(seeds):
            r = sv.start()
            enter(r, cast, 1100)
            played = 0
            while r.m[STATE] in (15, 18, 40) and played < frames:
                random_play(r, 600, seed=900 + 37 * seed + played)
                played += 600
            r.pb.stop(save=False)


# Fire Modern's map pieces (the 00:1AF6 table's entry 3): a piece is width, height, map address, tiles
FIRE_PIECES = 0x0A, 0x74B7
CARRIAGE_ROCKING = (9, 10)


def pieces(sv):
    """Fire Modern with the carriage's rocking pieces on the map, one after the other: each piece's tiles go where
    the game's VBlank queue writes them when a Toad lands"""
    data = open(sv.rom, "rb").read()
    bank, table = FIRE_PIECES
    at = lambda a: (bank - 1) * 0x4000 + a
    r = sv.start()
    start_game(r, "fire", True)
    r.tick(120)

    for n in CARRIAGE_ROCKING:
        p = at(table + 2 * n)
        src = at(data[p] | data[p + 1] << 8)
        w, h, dest = data[src], data[src + 1], data[src + 2] | data[src + 3] << 8
        for y in range(h):
            for x in range(w):
                r.m[dest + 32 * y + x] = data[src + 4 + w * y + x]
        r.tick(SETTLE_FRAMES)

    r.pb.stop(save=False)


if __name__ == "__main__":
    rom, outdir, what = sys.argv[1:4]
    os.makedirs(outdir, exist_ok=True)
    sv = Survey(rom, outdir)
    {"menus": menus, "games": games, "states": states, "credits": credits, "pieces": pieces}[what](sv)
    sv.save()
