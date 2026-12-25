"""Re-indexed sprite tiles: new color indexes for the game's own pixels, for a figure whose art
uses one index for two things (Mario's black is his outline and the fill of his cap, hair and
overalls at once).

A Figure composes each pose from its metasprite entries and gives every pixel a class: black
(index 3) beside transparency or the pose's edge is "outline", other black is "black", index 2
is "gray" and index 1 is "white" (as OBP0 $D0 shows them). Regions rename pixels where a rule
cannot know. recolor() then maps the classes to colors, picks each tile's OBJ palette and stores
the new indexes per entry; the build shows them from VRAM bank 1 (see sprites.bank1_tiles).

    mario = redraw.Figure(screen, 5, poses.spans((19, 29)), skip={0x4A})
    mario.region("cap", 19, rect=(4, 0, 11, 2), of="gray white")
    redraw.recolor(screen, mario, {"outline": BLACK, "black": BLUE, "gray": SKIN,
                                   "white": SKIN, "cap": RED}, palettes=["cap", "overalls"])

A class belongs to a tile pixel, not to one pose: a region named in one pose holds wherever the
tile is shown (its mirrored twin, a pose that repeats it). Two regions, or two rule classes where
no region applies, that disagree about a tile pixel make recolor() refuse, naming both places.
"""

import collections

import baseline, design, designs, pal, poses, romdata, sprites

SHADE_NAMES = {1: "white", 2: "gray", 3: "black"}


class Pose:
    """One frame of a figure, drawn as the game draws it: `index[y][x]` is the visible original
    color index, `source[y][x]` the (entry number, tile row, tile column) it comes from"""

    def __init__(self, figure, frame, entries):
        self.figure, self.frame, self.entries = figure, frame, entries
        self.label = "pose %d:%d" % (figure.group, frame)
        x0, y0 = min(e.x for e in entries), min(e.y for e in entries)
        self.at = [(e.x - x0, e.y - y0) for e in entries]
        self.width = max(x for x, _ in self.at) + 8
        self.height = max(y for _, y in self.at) + 8
        self.index = [[0] * self.width for _ in range(self.height)]
        self.source = [[None] * self.width for _ in range(self.height)]

        # the first entry of a frame is in front
        for n in reversed(range(len(entries))):
            e, (ex, ey) = entries[n], self.at[n]
            attr = figure.rom.u8(e.bank, e.addr + 3)
            px = figure.pixels[figure.key(e)]
            for r in range(8):
                for c in range(8):
                    tr = 7 - r if attr & 0x40 else r
                    tc = 7 - c if attr & 0x20 else c
                    if px[tr][tc]:
                        self.index[ey + r][ex + c] = px[tr][tc]
                        self.source[ey + r][ex + c] = (n, tr, tc)

    def inside(self, x, y):
        return 0 <= x < self.width and 0 <= y < self.height

    def interior(self, rect, indexes=(1, 3), edge=False):
        """-> the pixels of rect (x0, y0, x1, y1 inclusive) whose original index is in `indexes`;
        unless `edge`, only those with an opaque pixel on each of four sides, so a flat fill keeps
        the figure's own black edge"""
        x0, y0, x1, y1 = rect
        out = []
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if not self.inside(x, y) or self.index[y][x] not in indexes:
                    continue
                around = [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
                if edge or all(self.inside(u, v) and self.index[v][u] for u, v in around):
                    out.append((x, y))
        return out

    def default_classes(self):
        near = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        out = [[None] * self.width for _ in range(self.height)]
        for y in range(self.height):
            for x in range(self.width):
                i = self.index[y][x]
                if not i:
                    continue
                edge = i == 3 and self.figure.outline and any(
                    not self.inside(x + dx, y + dy) or not self.index[y + dy][x + dx]
                    for dx, dy in near
                )
                out[y][x] = "outline" if edge else SHADE_NAMES[i]
        return out


class Figure:
    def __init__(self, screen, group, frames, skip=(), keep=None, outline=True):
        """the poses `frames` of metasprite group `group` as one figure, leaving out entries of the tiles in `skip`
        (drops and sparks that keep their own palette), and with keep(entry) those it rejects (the other figure of poses
        that show two). outline=False: no black is outline (for a figure whose limbs move, where one pixel is edge in
        one pose and inside in another)."""
        self.screen, self.group = screen, group
        self.rom = baseline.current.rom
        self.state = romdata.NAMES.index(screen.name)
        self.outline = outline
        self.regions = []  # (class, pose frame, {(x, y)}, classes it renames or None)

        skip = set(skip)
        found = [
            e
            for e in poses.entries(group, frames)
            if e.tile not in skip and (keep is None or keep(e))
        ]
        frames_of_state = designs.frames_for(self.rom, self.state)

        # a tile the game reloads has a version per entry (sprites.tile_version)
        self.pixels = {}  # (tile, version or None) -> 8x8 indexes
        self.versions = {}  # (bank, entry) -> version
        for e in found:
            try:
                v, px = sprites.tile_version(
                    self.state, (e.bank, e.addr), e.tile, frames_of_state
                )
            except sprites.SpriteError as err:
                raise design.DesignError("%s: pose %d:%d, %s" % (screen.name, group, e.frame, err))
            self.versions[(e.bank, e.addr)] = v
            self.pixels[(e.tile, v)] = px

        by_frame = collections.defaultdict(list)
        for e in found:
            by_frame[e.frame].append(e)
        self.poses = {f: Pose(self, f, es) for f, es in sorted(by_frame.items())}

    def key(self, e):
        """-> (tile, version) of the copy an entry shows"""
        return e.tile, self.versions[(e.bank, e.addr)]

    def region(self, cls, frames, rect=None, pixels=None, of=None):
        """Pixels of the pose(s) `frames` (pose coordinates, from its top left) that
        belong to class `cls`: a rect (x0, y0, x1, y1) inclusive and/or pixels "x,y x,y". `of`
        limits it to pixels whose class is one of these ("black outline"). Later regions win."""
        if isinstance(frames, int):
            frames = [frames]
        if isinstance(pixels, str):
            pixels = [tuple(int(v) for v in p.split(",")) for p in pixels.split()]
        area = set(pixels or ())
        if rect:
            area |= {
                (x, y) for y in range(rect[1], rect[3] + 1) for x in range(rect[0], rect[2] + 1)
            }
        for f in frames:
            if f not in self.poses:
                raise design.DesignError(
                    "%s: region %s names pose %d:%d, which is not part of the figure"
                    % (self.screen.name, cls, self.group, f)
                )
            self.regions.append((cls, f, area, set(of.split()) if of else None))

    def pose_classes(self, pose):
        """-> (classes[y][x], named[y][x]): the class of every visible pixel, and whether a region
        gave it"""
        classes = pose.default_classes()
        named = [[False] * pose.width for _ in range(pose.height)]
        for cls, f, area, of in self.regions:
            if f != pose.frame:
                continue
            for x, y in area:
                if not pose.inside(x, y) or classes[y][x] is None:
                    continue
                if of is None or classes[y][x] in of:
                    classes[y][x], named[y][x] = cls, True
        return classes, named

    def tile_classes(self):
        """-> {tile: 8x8 class names (None where transparent)}. Raises DesignError listing every
        tile pixel that two poses classify differently."""
        votes = collections.defaultdict(lambda: ([], []))  # (tile, r, c) -> (named, rule)
        for pose in self.poses.values():
            classes, named = self.pose_classes(pose)
            for y in range(pose.height):
                for x in range(pose.width):
                    if pose.source[y][x] is None:
                        continue
                    n, r, c = pose.source[y][x]
                    where = "%s at %d,%d" % (pose.label, x, y)
                    votes[(self.key(pose.entries[n]), r, c)][0 if named[y][x] else 1].append(
                        (classes[y][x], where)
                    )

        out = {t: [[None] * 8 for _ in range(8)] for t in self.pixels}
        problems = []
        for (t, r, c), (named, rule) in sorted(votes.items()):
            said = named or rule
            kinds = sorted({cls for cls, _ in said})
            if len(kinds) > 1:
                first = {cls: where for cls, where in reversed(said)}
                problems.append(
                    "tile %s pixel %d,%d is %s"
                    % (label(t), c, r, " but ".join("%s in %s" % (k, first[k]) for k in kinds))
                )
            out[t][r][c] = kinds[0]

        # a pixel some front entry always hides keeps the class the tile alone would give it
        for t, px in self.pixels.items():
            for r in range(8):
                for c in range(8):
                    if px[r][c] and out[t][r][c] is None:
                        out[t][r][c] = SHADE_NAMES[px[r][c]]

        if problems:
            raise design.DesignError(
                "%s: %d tile pixels are classified differently in different poses:\n  %s"
                % (self.screen.name, len(problems), "\n  ".join(problems[:30]))
            )

        return out


def label(key):
    """a (tile, version) key as text: "A0", or "A0 version 1" for a reloaded tile"""
    tile, version = key
    return "%02X" % tile if version is None else "%02X version %d" % (tile, version)


def recolor(screen, figure, colors, palettes):
    """Maps the figure's classes to `colors` ({class: "#rrggbb", or None for clear}) and gives each tile the first
    OBJ palette in `palettes` (names the screen declared with obj()) that holds every color the
    tile needs; an entry painted before keeps its palette, which must hold them. Stores the new
    indexes in screen.entry_pixels. -> report lines, one per tile."""
    classes = figure.tile_classes()
    missing = sorted({k for g in classes.values() for row in g for k in row if k} - set(colors))
    if missing:
        raise design.DesignError(
            "%s: recolor() has no color for the classes %s" % (screen.name, " ".join(missing))
        )
    declared = {name: cs for name, cs in screen.objpals}
    declared.update({name: cs for name, cs, _ in getattr(screen, "floats", [])})

    # a class whose color is None is clear (index 0), so what is behind the sprite shows
    rgb = {k: pal.rgb555(v) for k, v in colors.items() if v is not None}
    shown = lambda k: k and colors[k] is not None

    entries = collections.defaultdict(list)
    for pose in figure.poses.values():
        for e in pose.entries:
            entries[figure.key(e)].append((e, pose.label))

    report = []
    for t, grid in sorted(classes.items()):
        need = {rgb[k] for row in grid for k in row if shown(k)}
        fits = [p for p in palettes if need <= set(declared.get(p, ()))]
        if not fits:
            raise design.DesignError(
                "%s: tile %s needs the colors of %s, and none of the palettes %s holds them all"
                % (screen.name, label(t), " ".join(sorted({k for row in grid for k in row if k})),
                   " ".join(palettes))
            )

        chosen = {}
        for e, where in entries[t]:
            name = screen.entry_palette.get((e.bank, e.addr)) or fits[0]
            if not need <= set(declared[name]):
                raise design.DesignError(
                    "%s: %s entry %d (tile %s) is painted %s, which lacks colors the tile needs"
                    % (screen.name, where, e.index, label(t), name)
                )
            chosen[(e.bank, e.addr)] = (name, e, where)

        first = None
        for name, e, where in chosen.values():
            px = [
                [declared[name].index(rgb[k]) + 1 if shown(k) else 0 for k in row] for row in grid
            ]

            # VRAM bank 1 holds one copy of the tile for every entry that draws it
            if first is None:
                first = (px, where, name)
            elif px != first[0]:
                raise design.DesignError(
                    "%s: tile %s needs other indexes in %s (palette %s) than in %s (palette %s)"
                    % (screen.name, label(t), where, name, first[1], first[2])
                )

            key = (e.bank, e.addr)
            before = screen.entry_pixels.get(key)
            if before is not None and before != px:
                raise design.DesignError(
                    "%s: %s entry %d (tile %s) was given other pixels before"
                    % (screen.name, where, e.index, label(t))
                )

            screen.entry_pixels[key] = px
            if key not in screen.entry_palette:
                poses.paint(screen, name, [e])

        used = sorted({k for row in grid for k in row if k})
        names = sorted({n for n, _, _ in chosen.values()})
        report.append(
            "tile %s  %s: %s"
            % (label(t), "/".join(names), ", ".join("%s %s" % (k, colors[k]) for k in used))
        )

    return report


def nudge(screen, e, dx, dy, px):
    """Moves the entry `e` within its pose by (dx, dy) screen pixels and gives it the tile rows `px` (as its flips read
    them): a sprite with an empty edge takes over pixels whose color a neighbor's palette lacks"""
    rom = baseline.current.rom
    key = (e.bank, e.addr)
    if not hasattr(screen, "nudged"):
        screen.nudged = {}
    screen.nudged[key] = (dx, dy)
    screen.entry_pixels[key] = px
    changes = getattr(screen, "rom_changes", {})
    changes[romdata.off(e.bank, e.addr)] = rom.u8(e.bank, e.addr) + dy & 255
    changes[romdata.off(e.bank, e.addr + 1)] = rom.u8(e.bank, e.addr + 1) + dx & 255
    screen.rom_changes = changes


def share_out(screen, pose, color_at, moves):
    """Draws a pose from its painted entries, some of them moved: each pixel goes to the first entry that covers it and
    whose palette has its color. moves: {tile: (dx, dy)}, dx mirrored for a tile drawn mirrored"""
    declared = {name: cs for name, cs in screen.objpals}
    want = {
        (x, y): pal.rgb555(color_at(x, y))
        for y in range(pose.height) for x in range(pose.width) if pose.source[y][x]
    }
    for e, (ex, ey) in zip(pose.entries, pose.at):
        attr = pose.figure.rom.u8(e.bank, e.addr + 3)
        dx, dy = moves.get(e.tile, (0, 0))
        dx = -dx if attr & 0x20 else dx
        colors = declared[screen.entry_palette[(e.bank, e.addr)]]
        px = [[0] * 8 for _ in range(8)]
        for r in range(8):
            for c in range(8):
                at = (ex + dx + c, ey + dy + r)
                if want.get(at) in colors:
                    px[7 - r if attr & 0x40 else r][7 - c if attr & 0x20 else c] = colors.index(want.pop(at)) + 1
        if dx or dy or px != pose.figure.pixels[pose.figure.key(e)]:
            nudge(screen, e, dx, dy, px)

    if want:
        raise design.DesignError("%s: %s: no entry has the colors of %s" % (screen.name, pose.label, sorted(want)))


def keep_in_bank_0(screen, figs):
    """drops the new pixels of entries whose tile kept its own: the engine writes at most 255 tiles to bank 1"""
    for fig in figs:
        for pose in fig.poses.values():
            for e in pose.entries:
                if screen.entry_pixels.get((e.bank, e.addr)) == fig.pixels[fig.key(e)]:
                    del screen.entry_pixels[(e.bank, e.addr)]


def flood(pose, seeds, indexes=(1, 2), rows=None):
    """-> the pixels of these original indexes reached from the seeds through them, 4-connected, within `rows`"""
    todo, seen = list(seeds), set()
    while todo:
        x, y = todo.pop()
        if (x, y) in seen or not pose.inside(x, y) or pose.index[y][x] not in indexes or rows and y not in rows:
            continue
        seen.add((x, y))
        todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return seen
