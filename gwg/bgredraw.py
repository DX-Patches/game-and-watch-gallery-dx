"""Re-indexed background tiles for figures the game draws in the background (the ending's Peach,
Toads, Yoshi and Donkey Kong Jr.): the background counterpart of redraw.py. The design model
gives every pixel of one original index the same color in a cell, so where the art uses one gray
for two things (Peach's hair and her dress) only new indexes per pixel can tell them apart.

    art = bgredraw.Art(screen)
    art.region("hair", 0, rect=(112, 45, 127, 55), of="1")      # frame 0, pixels of index 1
    art.look(window, cells="15,10 16,10")   # unclassed pixels there take window's role colors
    art.colors(hair=YELLOW, ...)
    screen.compile = art.compile

A class belongs to a tile pixel, so every cell that shows the tile shows it alike; two regions
that disagree about a tile pixel are refused, naming both places. After the design model has
compiled the screen, every cell that shows a classed tile (or has a look) gets its tiles
re-indexed into the cell's own palette: a classed pixel takes its class color, any other pixel
the color its role has in the cell's look (or its own palette). The cell's palette must hold
every such color, and a tile must come out the same in every cell that shows it. The result is
checked pixel by pixel against every recorded frame."""

import collections

import attrs, design, pal


class Art:
    def __init__(self, screen):
        self.screen = screen
        self.regions = []  # (class, frames, {(x, y)}, original indexes or None)
        self.looks = {}  # cell -> BGPalette whose role colors unclassed pixels take
        self.borrowed = {}  # cell -> (BGPalette, name of the palette whose slot it shares)
        self.class_colors = {}

    def region(self, cls, frames, rect=None, pixels=None, of=None):
        """Screen pixels of the recorded frame(s) `frames` that belong to class `cls`: a rect
        (x0, y0, x1, y1) inclusive and/or pixels "x,y x,y". `of` limits it to original color
        indexes and paper roles ("1 2", "W": enclosed white). Later regions win within a frame."""
        if isinstance(frames, int):
            frames = [frames]
        if isinstance(pixels, str):
            pixels = [tuple(int(v) for v in p.split(",")) for p in pixels.split()]
        area = set(pixels or ())
        if rect:
            area |= {
                (x, y) for y in range(rect[1], rect[3] + 1) for x in range(rect[0], rect[2] + 1)
            }
        self.regions.append((cls, list(frames), area, set(of.split()) if of else None))

    def fill(self, cls, frames, seed, rect, through="0 1 2", of=None):
        """Like region(), for the pixels reached from `seed` (x, y) through pixels of these
        indexes or roles, inside rect: one side of an outline ("the window, not the cap")."""
        if isinstance(frames, int):
            frames = [frames]
        through = set(through.split())

        def area(role):
            seen, todo = set(), [seed]
            while todo:
                x, y = todo.pop()
                if (x, y) in seen or not (rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]):
                    continue
                if not set(role(x, y)) & through:
                    continue
                seen.add((x, y))
                todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
            return seen

        self.regions.append((cls, list(frames), area, set(of.split()) if of else None))

    def look(self, palette, rect=None, cells=None):
        """Cells (x0, y0, x1, y1 inclusive, or "x,y x,y") whose unclassed pixels take their
        role's color in `palette` (a design.BGPalette, which need not be one of the eight)."""
        if isinstance(cells, str):
            cells = [tuple(int(v) for v in c.split(",")) for c in cells.split()]
        cells = list(cells or [])
        if rect:
            cells += [
                (x, y) for y in range(rect[1], rect[3] + 1) for x in range(rect[0], rect[2] + 1)
            ]
        for c in cells:
            self.looks[c] = palette

    def borrow(self, palette, cells, slot):
        """Cells ("x,y x,y") shown in `palette`, which is none of the eight: it takes the slot of
        palette `slot` in the rows of these cells, while that palette's own cells lie lower down
        (the engine changes the slot's colors twice a frame: attrs.py)."""
        cells = [tuple(int(v) for v in c.split(",")) for c in cells.split()]
        for c in cells:
            self.looks[c] = palette
            self.borrowed[c] = (palette, slot)

    def cell_palette(self, s, x, y):
        return self.borrowed[(x, y)][0] if (x, y) in self.borrowed else s.bgpals[s.attr[y][x] & 7]

    def colors(self, **colors):
        self.class_colors.update({k: pal.rgb555(v) for k, v in colors.items()})

    def tile_classes(self, frames, sems=None):
        """-> {(tile, row, column): class}. Raises DesignError for tile pixels that two places
        classify differently. sems: {frame: roles per pixel} from Screen.classified."""
        if sems is None:
            sems = {fi: sem for fi, _, sem, _ in self.screen.classified(frames)}
        votes = collections.defaultdict(dict)  # (t, r, c) -> {class: where}
        for fi in sorted({f for _, fs, _, _ in self.regions for f in fs}):
            frame, sem = frames[fi], sems[fi]
            m = frame.bgmap()

            def role(x, y):
                i = frame.tile(m[y // 8][x // 8])[y % 8][x % 8]
                return str(i), sem[y][x]

            said = {}
            for cls, fs, area, of in self.regions:
                if fi not in fs:
                    continue
                for x, y in area(role) if callable(area) else area:
                    if of is not None and not set(role(x, y)) & of:
                        continue
                    said[(x, y)] = (cls, m[y // 8][x // 8])

            for (x, y), (cls, t) in said.items():
                votes[(t, y % 8, x % 8)].setdefault(cls, "frame %d at %d,%d" % (fi, x, y))

        out, problems = {}, []
        for (t, r, c), found in sorted(votes.items()):
            if len(found) > 1:
                problems.append(
                    "tile %02X pixel %d,%d is %s"
                    % (t, c, r, " but ".join("%s in %s" % kv for kv in sorted(found.items())))
                )
            out[(t, r, c)] = next(iter(found))

        if problems:
            raise design.DesignError(
                "%s: %d tile pixels are classified differently in different places:\n  %s"
                % (self.screen.name, len(problems), "\n  ".join(problems[:30]))
            )

        missing = sorted(set(out.values()) - set(self.class_colors))
        if missing:
            raise design.DesignError(
                "%s: no color for the classes %s" % (self.screen.name, " ".join(missing))
            )
        return out

    def managed(self, frames, classes):
        tiles = {t for t, _, _ in classes}
        cells = set(self.looks)
        for frame in frames:
            m = frame.bgmap()
            cells |= {(x, y) for y in range(18) for x in range(20) if m[y][x] in tiles}
        return cells

    def wanted(self, s, frames):
        """-> per recorded frame, 144 rows of 160 colors: what every pixel should show"""
        sems = {fi: (sem, m) for fi, _, sem, m in s.classified(frames)}
        classes = self.tile_classes(frames, {fi: v[0] for fi, v in sems.items()})
        managed = self.managed(frames, classes)
        out = []
        for fi in range(len(frames)):
            sem, m = sems[fi]
            img = [[0] * 160 for _ in range(144)]
            for y in range(18):
                for x in range(20):
                    own = self.cell_palette(s, x, y)
                    look = self.looks.get((x, y), own) if (x, y) in managed else own
                    t = m[y][x]
                    for r in range(8):
                        for c in range(8):
                            cls = classes.get((t, r, c)) if (x, y) in managed else None
                            if cls:
                                v = self.class_colors[cls]
                            else:
                                v = look.colors[look.where[sem[y * 8 + r][x * 8 + c]]]
                            img[y * 8 + r][x * 8 + c] = v

            out.append(img)

        return out, managed

    def compile(self, frames):
        """Screen.compile, then the figures' tiles re-indexed; set as the screen's compile."""
        s = design.Screen.compile(self.screen, frames)
        want, managed = self.wanted(s, frames)
        errs = collections.Counter()
        for x, y in managed:
            s.attr[y][x] &= 7
        for (x, y), (palette, slot) in self.borrowed.items():
            s.attr[y][x] = s.palette_index(slot)

        # tiles that cells outside the figures show from bank 1 keep the copy the model made
        locked = {
            frame.bgmap()[y][x]
            for frame in frames
            for y in range(18)
            for x in range(20)
            if (x, y) not in managed and s.attr[y][x] & 8
        }
        need = collections.defaultdict(list)  # cell -> [(tile, new indexes)] over the frames
        for fi, frame in enumerate(frames):
            m = frame.bgmap()
            for x, y in sorted(managed):
                p = self.cell_palette(s, x, y)
                px = [[0] * 8 for _ in range(8)]
                for r in range(8):
                    for c in range(8):
                        v = want[fi][y * 8 + r][x * 8 + c]
                        if v not in p.colors:
                            errs["cell %d,%d (palette %s) cannot show #%02x%02x%02x"
                                 % ((x, y, p.name) + pal.rgb888(v))] += 1
                            continue
                        px[r][c] = p.colors.index(v)
                need[(x, y)].append((m[y][x], px))

        # a cell stays in bank 0 while the game's own pixels give it the wanted colors; a tile
        # has one copy in bank 1 for all the cells that need another
        copy = {}
        for (x, y), shown in sorted(need.items()):
            if all(px == frames[0].tile(t) for t, px in shown):
                continue
            s.attr[y][x] |= 8
            for t, px in shown:
                had = copy.setdefault(t, (px, (x, y)))
                if had[0] != px:
                    errs["tile %02X needs other indexes at cell %d,%d than at cell %d,%d"
                         % ((t, x, y) + had[1])] += 1

        for t, (px, _) in copy.items():
            if t in locked and s.bank1.get(t, frames[0].tile(t)) != px:
                errs["tile %02X: a cell outside the figures already shows another copy" % t] += 1
            elif px == frames[0].tile(t):
                s.bank1.pop(t, None)
            else:
                s.bank1[t] = px

        for t in list(s.bank1):
            if t not in copy and t not in locked and t not in s.patches.values():
                del s.bank1[t]

        # every pixel of every recorded frame, as the hardware will show it
        for fi, frame in enumerate(frames):
            m = frame.bgmap()
            for y in range(18):
                for x in range(20):
                    if (x, y) in s.patches:
                        continue
                    t = m[y][x]
                    a = s.attr[y][x]
                    px = s.bank1.get(t, frame.tile(t)) if a & 8 else frame.tile(t)
                    colors = self.cell_palette(s, x, y).colors
                    bad = sum(
                        colors[px[r][c]] != want[fi][y * 8 + r][x * 8 + c]
                        for r in range(8)
                        for c in range(8)
                    )
                    if bad:
                        errs["cell %d,%d shows %d pixels in other colors than wanted"
                             % (x, y, bad)] += 1

        s.errors = {}
        s.check_hidden_sprites(frames)
        s.check_animated_tiles(frames)
        for msg, (n, fi) in s.errors.items():
            errs[msg] += n
        if errs:
            lines = ["  %s  [x%d]" % kv for kv in sorted(errs.items())]
            raise design.DesignError(
                "%s: %d problems\n%s" % (s.name, len(lines), "\n".join(lines[:40]))
            )

        if self.borrowed:
            slots = s.__dict__.setdefault("raster_slots", {})
            for (x, y), (palette, slot) in self.borrowed.items():
                cells = {c for c, (_, other) in self.borrowed.items() if other == slot}
                rows = [cy for _, cy in cells]
                slots[s.palette_index(slot)] = (list(palette.colors), (min(rows), max(rows)), cells)
            attrs.set_raster(s)

        return s
