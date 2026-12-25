"""Colorization design model shared by the DX patches.

A Screen holds BG palettes written in "semantic" slots, paint rules that give every tilemap
cell a palette, sprite palettes, and marks that tell background paper from enclosed white.

Roles of a BG palette (each pixel of the original art has exactly one):
  E, F, G, H  paper: color-0 pixels reachable from that region's seed cells (sky, water, ...)
  W           enclosed white: color-0 pixels no paper region reaches (defaults to the first paper)
  L, D, K     the original light gray, dark gray and black
Roles may share a color; at most four different colors per palette. When a cell's pixels
need different indexes than the original tile has, a re-indexed copy of that tile goes to
VRAM bank 1 and the cell's attribute selects it, so the original graphics stay untouched.
"""

from collections import namedtuple

import pal as palmod

PAPERS = "EFGHW"
INKS = {"L": 1, "D": 2, "K": 3}  # role -> index it has in the original art


# a sprite of our own: 8x8 color indexes, 0 where the background stays
Cover = namedtuple("Cover", "x y palette rows")


class DesignError(Exception):
    pass


class BGPalette:
    def __init__(self, name, first=None, **colors):
        """first: the paper role to keep at index 0 (default: the first of E F G H W given).
        Blank tiles are all index 0, so this is the paper that needs no re-indexed copy."""
        self.name = name
        for k in colors:
            if k not in PAPERS and k not in INKS:
                raise DesignError("palette %s: unknown role %s" % (name, k))
        c = {k: palmod.rgb555(v) for k, v in colors.items()}
        papers = [k for k in PAPERS if k in c]
        if "W" not in c and papers:
            c["W"] = c[papers[0]]
            papers.append("W")
        if first:
            papers.remove(first)
            papers.insert(0, first)

        slots = [None] * 4
        where = {}

        def place(role, order):
            v = c[role]
            if v in slots:
                where[role] = slots.index(v)
                return
            for i in order:
                if slots[i] is None:
                    slots[i] = v
                    where[role] = i
                    return
            raise DesignError("palette %s needs more than four colors" % name)

        if papers:
            place(papers[0], [0])  # keep paper at index 0, like the original art
        for role in "KDL":
            if role in c:
                place(role, [INKS[role], 1, 2, 3, 0])
        for role in papers[1:]:
            place(role, [1, 2, 3, 0])

        self.where = where
        self.colors = [v if v is not None else 0 for v in slots]



def _cells(text):
    """'x,y x,y' -> [(x, y), ...]"""
    return [tuple(int(v) for v in c.split(",")) for c in text.split()]


def _rect_cells(rect):
    return [(x, y) for y in range(rect[1], rect[3] + 1) for x in range(rect[0], rect[2] + 1)]


class Screen:
    def __init__(self, name):
        self.name = name
        self.bgpals = []  # BGPalette, index = hardware palette number
        self.rules = []  # (palette name, predicate(x, y, tile))
        self.seeds = []  # (region, cell): cells whose color-0 pixels are known paper
        self.force = {}  # (px, py) -> region letter or 'W'
        self.redrawn = {}  # (px, py) -> (its own role, the role it takes instead)
        self.objpals = []  # (name, [3 colors])
        self.sprite_rules = []  # (palette name, tiles, obp or None)
        self.stamps = []  # (x, y, pixel rows, palette): new art drawn over tilemap cells
        self.cover_rules = []  # (OBJ palette, color index, shade, rect): see cover
        self.second = {}  # (x, y) -> (palette name, tiles): see paint_second
        # (first scanline, palette, {role: color}): rows highlighted mid-frame, in menu order
        self.rasters = []
        self.wide = False  # classify the full 32-cell width instead of the visible 20
        self.close_gaps = False  # one-pixel gaps in an outline stop a paper region
        self.loose = set()  # cells where short-lived art may be a few pixels off (see tolerate)
        # {cell: 8x8 booleans}: pixels that behind-background sprites cover; from a survey
        self.behind_pixels = None

    # --- background ---
    def bg(self, name, slot=None, first=None, **colors):
        p = BGPalette(name, first, **colors)
        if slot is None:
            self.bgpals.append(p)
        else:
            while len(self.bgpals) <= slot:
                self.bgpals.append(None)
            self.bgpals[slot] = p
        return p

    def paint(self, palette, rect=None, cells=None, tiles=None):
        """later rules win. rect=(x0,y0,x1,y1) inclusive; cells='x,y x,y'; tiles=[numbers]"""
        if isinstance(cells, str):
            cells = _cells(cells)
        cellset = set(cells) if cells else None
        tileset = set(tiles) if tiles else None

        def pred(x, y, t):
            if rect and not (rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]):
                return False
            if cellset is not None and (x, y) not in cellset:
                return False
            if tileset is not None and t not in tileset:
                return False
            return True

        self.rules.append((palette, pred))

    def paint_second(self, palette, cells, tiles):
        """Cells that hold other art in the game's second mode: while one of `tiles` is shown
        there, they have this palette. The game's own hooks have to set it."""
        for c in _cells(cells):
            self.second[c] = (palette, set(tiles))

    def shows_second(self, cell, tile):
        return cell in self.second and tile in self.second[cell][1]

    def stamp(self, x, y, rows, palette):
        """new art at cell x,y: rows of digits 0-3 (hardware color index), 8 pixels per cell"""
        self.stamps.append((x, y, [[int(ch) for ch in row] for row in rows], palette))

    def cover(self, palette, color, of, rect):
        """A color the cells' BG palettes have no room for: a sprite of our own, behind all of the
        game's, that shows `color` of an OBJ palette on the pixels with the art's shade `of`.
        rect=(x0,y0,x1,y1) in screen pixels, inclusive, at most 8 x 8."""
        self.cover_rules.append((palette, color, of, rect))

    def raster(self, line, palette, **colors):
        """the game blackens 16 scanlines from `line` with a BGP trick; show these colors
        (roles L and D) in the palette used there instead"""
        self.rasters.append((line, palette, {k: palmod.rgb555(v) for k, v in colors.items()}))

    def paper(self, cells=None, region="E", rect=None):
        """cells (or a rect of cells) whose color-0 pixels belong to a paper region. Every
        region then grows outward at the same speed, so where an outline has gaps the border
        settles at the gap as long as both sides are seeded close to it."""
        if isinstance(cells, str):
            cells = _cells(cells)
        cells = list(cells or [])
        if rect:
            cells += _rect_cells(rect)
        self.seeds += [(region, c) for c in cells]

    def tolerate(self, rect):
        """Cells where passing art is drawn over leaky scenery, so the same tile can be
        classified a little differently from frame to frame. The first classification is
        kept and later ones are not errors; compile() counts them in self.tolerated."""
        self.loose |= set(_rect_cells(rect))

    def mark(self, sem, pixels):
        """force single pixels ('x,y x,y' in screen pixels) into a paper region, or to 'W'"""
        if isinstance(pixels, str):
            pixels = _cells(pixels)
        for p in pixels:
            self.force[p] = sem

    def ink(self, role, pixels, of="L"):
        """give single pixels ('x,y x,y' in screen pixels) of the shade `of` another role, where
        one shade of the art stands for two things in the same cell"""
        if isinstance(pixels, str):
            pixels = _cells(pixels)
        for p in pixels:
            self.redrawn[p] = of, role

    # --- sprites ---
    def obj(self, name, colors):
        self.objpals.append((name, [palmod.rgb555(c) for c in colors.split()]))

    def sprite(self, palette, tiles, obp=None):
        self.sprite_rules.append((palette, list(tiles), obp))

    # --- compile ---
    def palette_index(self, name):
        for i, p in enumerate(self.bgpals):
            if p is not None and p.name == name:
                return i
        raise DesignError("%s: no BG palette %s" % (self.name, name))

    def classify(self, frame):
        """frame: object with bgmap() and tile(n). -> sem[y][x] over a 256 x 144 px area"""
        m = frame.bgmap()
        W = 256 if self.wide else 160
        H = 144
        idx = [[0] * W for _ in range(H)]
        for ty in range(H // 8):
            for tx in range(W // 8):
                px = frame.tile(m[ty][tx])
                for r in range(8):
                    idx[ty * 8 + r][tx * 8 : tx * 8 + 8] = px[r]

        sem = [["W" if v == 0 else "?LDK"[v] for v in row] for row in idx]

        ink = lambda x, y: 0 <= x < W and 0 <= y < H and idx[y][x] != 0
        gap = set()
        if self.close_gaps:
            for y in range(H):
                for x in range(W):
                    if idx[y][x] == 0 and (
                        (ink(x, y - 1) and ink(x, y + 1))
                        or (ink(x - 1, y) and ink(x + 1, y))
                        or (ink(x - 1, y - 1) and ink(x + 1, y + 1))
                        or (ink(x + 1, y - 1) and ink(x - 1, y + 1))
                    ):
                        gap.add((x, y))

        front = [
            (x * 8 + c, y * 8 + r, rg)
            for rg, (x, y) in self.seeds
            for r in range(8)
            for c in range(8)
            if x * 8 < W and y * 8 < H
        ]
        front += [(x, y, v) for (x, y), v in self.force.items() if v != "W"]

        while front:
            nxt = []
            for x, y, rg in front:
                if not (0 <= x < W and 0 <= y < H) or idx[y][x] != 0 or sem[y][x] != "W":
                    continue
                if self.force.get((x, y), rg) != rg or (x, y) in gap:
                    continue
                sem[y][x] = rg
                nxt += [(x + 1, y, rg), (x - 1, y, rg), (x, y + 1, rg), (x, y - 1, rg)]
            front = nxt

        # a gap pixel joins the region beside it; the later letter wins
        for x, y in sorted(gap):
            near = [
                sem[b][a]
                for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
                if 0 <= a < W and 0 <= b < H and sem[b][a] in PAPERS[:-1]
            ]
            if near:
                sem[y][x] = max(near)

        for (x, y), (of, role) in self.redrawn.items():
            if sem[y][x] == of:
                sem[y][x] = role

        return sem, m

    def classified(self, frames):
        """yield (index, frame, sem, tilemap). A cell that still shows its pristine tile keeps the
        pristine classification, so moving objects next to it cannot change how it is colored."""
        sem0, m0 = self.classify(frames[0])
        yield 0, frames[0], sem0, m0
        cols = len(sem0[0]) // 8

        for fi, frame in enumerate(frames[1:], 1):
            sem, m = self.classify(frame)
            for y in range(18):
                for x in range(cols):
                    # same number and same pixels: an animated tile keeps its number but not
                    # its pixels
                    if m[y][x] == m0[y][x] and frame.tile(m[y][x]) == frames[0].tile(m0[y][x]):
                        for r in range(8):
                            sem[y * 8 + r][x * 8 : x * 8 + 8] = sem0[y * 8 + r][x * 8 : x * 8 + 8]
            yield fi, frame, sem, m

    def compile(self, frames):
        """frames[0] is the pristine screen; the rest are gameplay snapshots of the same screen."""
        if len(self.bgpals) > 8 or len(self.objpals) > 8:
            raise DesignError("%s: more than 8 palettes" % self.name)

        cols = 32 if self.wide else 20
        base = frames[0].bgmap()
        attr = [[0] * 32 for _ in range(32)]
        cellpal = {}
        for y in range(18):
            for x in range(cols):
                name = None
                for pname, pred in self.rules:
                    if pred(x, y, base[y][x]):
                        name = pname
                if name is None:
                    raise DesignError("%s: cell %d,%d has no palette" % (self.name, x, y))
                cellpal[(x, y)] = self.palette_index(name)

        bank1 = {}
        owner = {}
        self.errors = errs = {}  # message -> how often; all reported at once
        self.tolerated = 0

        def roles(sem, x, y):
            return "".join(sorted({sem[y * 8 + r][x * 8 + c] for r in range(8) for c in range(8)}))

        for fi, frame, sem, m in self.classified(frames):
            for (x, y), pi in cellpal.items():
                t = m[y][x]
                second = self.shows_second((x, y), t)
                if second:
                    pi = self.palette_index(self.second[(x, y)][0])
                p = self.bgpals[pi]
                orig = frame.tile(t)
                missing = [s for s in roles(sem, x, y) if s not in p.where]
                if missing:
                    msg = "cell %d,%d tile %02X: role %s missing in palette %s" % (
                        x, y, t, "".join(missing), p.name
                    )
                    errs.setdefault(msg, [0, fi])[0] += 1
                    continue
                new = [[p.where[sem[y * 8 + r][x * 8 + c]] for c in range(8)] for r in range(8)]
                if second:
                    if new != orig:
                        msg = "cell %d,%d tile %02X: a second palette has to fit the art as it is"
                        errs.setdefault(msg % (x, y, t), [0, fi])[0] += 1
                    continue
                if new != orig:
                    if t in bank1 and bank1[t] != new:
                        if (x, y) in self.loose:
                            self.tolerated += 1
                            attr[y][x] = pi | 8
                            continue
                        ox, oy, orl = owner[t]
                        msg = (
                            "tile %02X needs two re-indexings under palette %s: "
                            "roles %s (e.g. cell %d,%d) vs %s at cell %d,%d"
                            % (t, p.name, roles(sem, x, y), x, y, orl, ox, oy)
                        )
                        # one line per tile
                        msg = next(
                            (k for k in errs if k.startswith(msg[: msg.index(" (e.g.")])), msg
                        )
                        errs.setdefault(msg, [0, fi])[0] += 1
                        continue
                    if t not in bank1:
                        bank1[t] = new
                        owner[t] = (x, y, roles(sem, x, y))
                    attr[y][x] = pi | 8
                elif not attr[y][x] & 8:
                    attr[y][x] = pi

        # stamps: the cell gets a tile number nothing else needs in bank 1, and the art goes there
        self.patches = {}
        busy = set(bank1) | {
            frame.bgmap()[y][x] for frame in frames for (x, y) in cellpal if attr[y][x] & 8
        }
        free = (n for n in range(255, -1, -1) if n not in busy)
        made = {}
        for sx, sy, rows, pname in self.stamps:
            pi = self.palette_index(pname)
            for cy in range(len(rows) // 8):
                for cx in range(len(rows[0]) // 8):
                    px = [rows[cy * 8 + r][cx * 8 : cx * 8 + 8] for r in range(8)]
                    key = str(px)
                    if key not in made:
                        made[key] = next(free)
                        bank1[made[key]] = px
                    self.patches[(sx + cx, sy + cy)] = made[key]
                    attr[sy + cy][sx + cx] = pi | 8
                    cellpal.pop((sx + cx, sy + cy), None)

        self.bank1, self.attr = bank1, attr
        self.covers = [self.make_cover(frames, *rule) for rule in self.cover_rules]
        if not errs:
            self.check(frames, cellpal)
            self.check_hidden_sprites(frames)
            self.check_animated_tiles(frames)
        if errs:
            lines = [
                "  %s  [x%d, first in frame %d]" % (m, n, fi) for m, (n, fi) in sorted(errs.items())
            ]
            raise DesignError(
                "%s: %d problems\n%s" % (self.name, len(lines), "\n".join(lines[:40]))
            )

        self.bg_colors = [(p.colors if p else [0] * 4) for p in self.bgpals] + (
            [[0] * 4] * (8 - len(self.bgpals))
        )
        self.obj_colors = [[0] + c for _, c in self.objpals] + [[0] * 4] * (8 - len(self.objpals))

        names = [n for n, _ in self.objpals]
        table = [0] * 256
        for pname, tiles, obp in self.sprite_rules:
            i = names.index(pname)
            for t in tiles:
                if obp in (None, 0):
                    table[t] = (table[t] & 0xF0) | i
                if obp in (None, 1):
                    table[t] = (table[t] & 0x0F) | i << 4

        self.sprite_table = table
        return self

    def make_cover(self, frames, palette, color, of, rect):
        x0, y0, x1, y1 = rect
        if x1 - x0 > 7 or y1 - y0 > 7:
            raise DesignError("%s: cover %s is larger than a sprite" % (self.name, rect))
        for y in range(y0 // 8, y1 // 8 + 1):
            for x in range(x0 // 8, x1 // 8 + 1):
                if len({str(f.tile(f.bgmap()[y][x])) for f in frames}) > 1:
                    raise DesignError(
                        "%s: the game changes cell %d,%d under a cover" % (self.name, x, y)
                    )
        first = frames[0]
        m = first.bgmap()
        rows = [[0] * 8 for _ in range(8)]
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if first.tile(m[y // 8][x // 8])[y % 8][x % 8] == INKS[of]:
                    rows[y - y0][x - x0] = color
        return Cover(x0, y0, [n for n, _ in self.objpals].index(palette), rows)

    def needed(self, sem, x, y, pi):
        p = self.bgpals[pi]
        return [[p.where[sem[y * 8 + r][x * 8 + c]] for c in range(8)] for r in range(8)]

    def check(self, frames, cellpal):
        """every cell, in every frame, must find exactly the pixels its palette needs in the bank it
        selects"""
        for fi, frame, sem, m in self.classified(frames):
            for (x, y), pi in cellpal.items():
                t = m[y][x]
                if self.shows_second((x, y), t):
                    continue
                orig = frame.tile(t)
                shown = self.bank1.get(t, orig) if self.attr[y][x] & 8 else orig
                if shown != self.needed(sem, x, y, pi):
                    if (x, y) in self.loose:
                        self.tolerated += 1
                        continue
                    msg = (
                        "cell %d,%d shows tile %02X, "
                        "but %s holds other pixels than palette %s needs"
                        % (x, y, t, "bank 1" if self.attr[y][x] & 8 else "bank 0", self.bgpals[pi].name)
                    )
                    self.errors.setdefault(msg, [0, fi])[0] += 1

    def check_hidden_sprites(self, frames):
        """A sprite with attribute bit 7 hides behind BG pixels of index 1-3. self.behind_pixels
        (from a survey) holds, per cell, the pixels such a sprite ever covered. Every tile shown
        there must keep those pixels' index-0 state, or the patch would change what the player
        sees."""
        if self.behind_pixels is None:
            raise DesignError(
                "%s: behind_pixels is not set. Give the screen {cell: 8 rows of 8 booleans} for "
                "the pixels that sprites with attribute bit 7 ever cover (from a survey of the "
                "game), or an empty dict once you have confirmed it never shows such sprites"
                % self.name
            )
        for fi, frame in enumerate(frames):
            m = frame.bgmap()
            for (x, y), mask in self.behind_pixels.items():
                if not self.attr[y][x] & 8 or (x, y) in self.patches:
                    continue
                t = m[y][x]
                old = frame.tile(t)
                new = self.bank1.get(t, old)
                if any(
                    mask[r][c] and (old[r][c] == 0) != (new[r][c] == 0)
                    for r in range(8)
                    for c in range(8)
                ):
                    msg = (
                        "cell %d,%d tile %02X: a sprite passes behind the background here, "
                        "and re-indexing changes what hides it" % (x, y, t)
                    )
                    self.errors.setdefault(msg, [0, fi])[0] += 1

    def check_animated_tiles(self, frames):
        """The game animates some tiles by rewriting their pixels in VRAM bank 0. A cell that
        selects bank 1 would show our frozen copy instead, so such tiles must stay in bank 0."""
        seen = {}
        for frame in frames:
            for n in range(384):
                seen.setdefault(n, set()).add(frame.vram[n * 16 : n * 16 + 16])
        moving = {n for n, v in seen.items() if len(v) > 1}
        base = lambda t, frame: t if frame.io[0x40] & 0x10 or t >= 128 else t + 256
        for fi, frame in enumerate(frames):
            m = frame.bgmap()
            for y in range(18):
                for x in range(20):
                    t = m[y][x]
                    if (
                        self.attr[y][x] & 8
                        and (x, y) not in self.patches
                        and base(t, frame) in moving
                    ):
                        msg = (
                            "cell %d,%d selects bank 1 but shows tile %02X, "
                            "whose pixels the game animates" % (x, y, t)
                        )
                        self.errors.setdefault(msg, [0, fi])[0] += 1
        self.animated = sorted(moving)

    # --- preview ---
    def preview(self, frame, sprites=True):
        import render

        rgb = lambda pals: [[palmod.rgb888(c) for c in p] for p in pals]
        bgc, objc = rgb(self.bg_colors), rgb(self.obj_colors)

        def bgcolors(tx, ty, t):
            if self.shows_second((tx, ty), t):
                return bgc[self.palette_index(self.second[(tx, ty)][0])]
            return bgc[self.attr[ty][tx] & 7]

        def bgtile(tx, ty, t):
            if (tx, ty) in self.patches:
                return self.bank1[self.patches[(tx, ty)]]
            if self.shows_second((tx, ty), t):
                return None
            return self.bank1.get(t) if self.attr[ty][tx] & 8 else None

        def objcolors(n, y, x, t, a):
            e = self.sprite_table[t]
            return objc[(e >> 4 if a & 0x10 else e) & 7]

        over_bg = {
            (c.x + x, c.y + y): objc[c.palette][v]
            for c in self.covers
            for y, row in enumerate(c.rows)
            for x, v in enumerate(row)
            if v
        }
        return render.render(frame, bgcolors, objcolors, sprites, bgtile, over_bg)
