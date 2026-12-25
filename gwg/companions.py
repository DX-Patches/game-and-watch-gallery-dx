"""Companion sprites: colors a figure's own palette lacks, on sprites over it.

A design gives every pixel of a figure its color (paint). Each tile's own sprite keeps the colors of one palette, with
index 0 elsewhere; the other pixels of each metasprite frame go to companion sprites, as few 8x8 windows as cover
them. Windows with the same pixels share one tile, mirrored where that helps, and each shape takes one vertical place
in its tile, chosen so the windows crowd the lines as little as possible.

The build (build) finds an anchor for each frame (an entry whose tile and flips no other frame of the state draws),
gives the windows bank-1 tile numbers and a palette slot, and writes companion_data.inc. The engine
(src/companion.asm) finds the anchor in the shadow OAM once a frame and writes the frame's companions after the game's
sprites."""

import collections
import itertools

import design
import floats
import pal
import poses
import redraw
import sprites

OVER, UNDER, LAST, MORE = 1, 2, 4, 8  # a record's kind (companion.asm)
FEW = 2  # a companion of this many pixels or less goes after the LAST figures', in a state that has any
CROWD_LINES = 7  # companion.asm's
LINE_SPRITES = 10  # what the hardware draws on a line
MOVED = 0x80  # a LAST figure with tiles under numbers of our own: in bank 0 those are other pictures
BEHIND = 0x80  # OAM attribute: the sprite is behind the background
FIRST_PAGE = 0x76  # the overlay bank's pages from here hold the states' anchor tables (companion.asm is at $7000)


def cover(pixels):
    """-> top-left corners of few 8x8 windows covering the pixel set: greedy, then a bounded exact search for fewer"""
    P = set(pixels)
    cands = sorted({(x - a, y - b) for x, y in P for a in range(8) for b in range(8)})
    cov = {w: frozenset(p for p in P if w[0] <= p[0] < w[0] + 8 and w[1] <= p[1] < w[1] + 8) for w in cands}
    left, best = set(P), []
    while left:
        w = max(cands, key=lambda w: len(cov[w] & left))
        best.append(w)
        left -= cov[w]

    def search(left, k):
        if not left:
            return []
        if k == 0:
            return None
        first = min(left, key=lambda p: (p[1], p[0]))
        opts = {}
        for w in cands:
            if first in cov[w]:
                s = cov[w] & left
                if not any(s < t for t in opts.values()):
                    opts = {u: t for u, t in opts.items() if not t < s}
                    if s not in opts.values():
                        opts[w] = s

        for w, s in sorted(opts.items(), key=lambda it: -len(it[1])):
            found = search(left - s, k - 1)
            if found is not None:
                return [w] + found
        return None

    while len(best) > 1:
        fewer = search(set(P), len(best) - 1)
        if fewer is None:
            break
        best = fewer

    return best


def shape(px):
    """a window's {(x, y): index} -> (its pixels from the bounding box's corner, the lesser of its two mirrorings),
    height, width, mirrored, and the box's left and top"""
    x0, y0 = min(x for x, _ in px), min(y for _, y in px)
    w, h = max(x for x, _ in px) - x0 + 1, max(y for _, y in px) - y0 + 1
    best = None
    for hf in (0, 1):
        t = tuple(sorted((((w - 1 - (x - x0)) if hf else x - x0), y - y0, v) for (x, y), v in px.items()))
        if best is None or t < best[0]:
            best = (t, hf)
    return best[0], h, w, best[1], x0, y0


def place(frames, held=None, rows=None, alone=None):
    """frames {frame: {"tops": [entry rows], "windows": [{"px": ...}]}}: one vertical place per shape in its tile,
    shared by every window of that shape, keeping each frame's busiest line low; held {row: sprites} counts other
    sprites the state shows on those rows of every frame; rows {(frame, window): first row in its tile} settles some by
    hand, and alone, likewise, some windows apart from the others of their shape (each place is a tile of its own).
    Fills each window's x, y, hf, grid."""
    inst = [(f, w, shape(w["px"])) for f, d in frames.items() for w in d["windows"]]
    height = {sh: h for _, _, (sh, h, _, _, _, _) in inst}
    off = {sh: 0 for sh in height}
    settled = {shape(frames[f]["windows"][n]["px"])[0]: o for (f, n), o in (rows or {}).items()}
    off.update(settled)
    own = {id(frames[f]["windows"][n]): o for (f, n), o in (alone or {}).items()}

    def row(w, sh):
        return own.get(id(w), off[sh])

    def cost():
        total = 0
        for f, d in frames.items():
            count = collections.Counter(held or {})
            for top in d["tops"]:
                for y in range(top, top + 8):
                    count[y] += 1
            for ff, w, (sh, h, wd, hf, x0, y0) in inst:
                if ff == f:
                    for y in range(y0 - row(w, sh), y0 - row(w, sh) + 8):
                        count[y] += 1
            most = max(count.values())
            total += 1000 * sum(max(0, v - LINE_SPRITES) for v in count.values()) + 30 * max(0, most - 8) + most
        return total

    best = cost()
    changed = True
    while changed:
        changed = False
        for sh, h in sorted(height.items()):
            for o in range(9 - h):
                if o == off[sh] or sh in settled:
                    continue
                old, off[sh] = off[sh], o
                c = cost()
                if c < best:
                    best, changed = c, True
                else:
                    off[sh] = old

    for f, w, (sh, h, wd, hf, x0, y0) in inst:
        grid = [[0] * 8 for _ in range(8)]
        for c, r, v in sh:
            grid[r + row(w, sh)][c] = v
        w.update(x=x0 + wd - 8 if hf else x0, y=y0 - row(w, sh), hf=hf, grid=grid)


def paint(screen, group, figures, color_at, base, extra, most=1, held=None, apart=(), unseen=(),
          behind=False, over=(), under=(), last=(), rows=None, alone=None):
    """Colors the figures' poses pixel by pixel: sets the entries' pixels and palettes, and screen.companions.
    -> report lines

    figures: {name: redraw.Figure}; color_at(name, key, r, c) -> "#rrggbb", or None for a pixel no pose shows
    base: {name: [palettes its tiles' own sprites may take]}; extra: [palettes companions may take], the first preferred
    most: how many of these frames one OAM may hold at once; held, rows, alone: place's
    apart: tile pixels (tile, row, column) whose companions take windows of their own, so that place can move them
    unseen: frames of the group the game never draws, which an anchor need not tell from the others
    behind: the game also draws the frames behind the background, and their companions with them
    over: poses the game draws for one frame together with the pose before them, which is one of `under` and goes a
        frame early if the OAM has no room for their companions
    last: poses whose companions a full OAM or a line with more than ten sprites drops before the others'; without
        room for them the figure shows the game's own tiles"""
    declared = {n: list(cs) for n, cs in screen.objpals}
    declared.update({n: list(cs) for n, cs, _ in getattr(screen, "floats", [])})
    owner = {}
    colors = {}  # (name, key) -> {(r, c): rgb555}
    for name, fig in figures.items():
        for k in fig.versions:
            owner[k] = (name, fig)
        for key, px in fig.pixels.items():
            colors[(name, key)] = {}
            for r in range(8):
                for c in range(8):
                    hexc = color_at(name, key, r, c) if px[r][c] else None
                    if hexc is not None:
                        colors[(name, key)][(r, c)] = pal.rgb555(hexc)

    rank = {n: i for i, n in enumerate(extra)}
    painted = collections.defaultdict(set)  # (name, key) -> palettes its entries were painted before
    for name, fig in figures.items():
        for pose in fig.poses.values():
            for e in pose.entries:
                if (e.bank, e.addr) in screen.entry_palette:
                    painted[(name, fig.key(e))].add(screen.entry_palette[(e.bank, e.addr)])

    choice = {}
    for (name, key), cs in colors.items():
        need = set(cs.values())
        best = None
        for b in sorted(painted[(name, key)]) or base[name]:
            rest = need - set(declared[b])
            for k in range(3):
                for comps in itertools.combinations([n for n in extra if n != b], k):
                    covered = set().union(*[set(declared[c]) for c in comps]) if comps else set()
                    if not rest <= covered:
                        continue
                    plan, left = [], set(rest)
                    for c in comps:
                        plan.append((c, left & set(declared[c])))
                        left -= set(declared[c])
                    if any(not got for _, got in plan):
                        continue
                    score = (1 + k, base[name].index(b) if b in base[name] else 0, sum(rank[c] for c in comps))
                    if best is None or score < best[0]:
                        best = (score, b, plan)

                if best is not None and best[0][0] == 1 + k:
                    break

        if best is None:
            raise design.DesignError(
                "%s: no palettes among %s hold the colors of %s tile %s"
                % (screen.name, base[name] + extra, name, redraw.label(key))
            )

        choice[(name, key)] = (best[1], best[2])

    # each tile's own sprite: its base palette's colors, index 0 where a companion draws
    screen.companion_entries = getattr(screen, "companion_entries", set())
    for name, fig in figures.items():
        for pose in fig.poses.values():
            for e in pose.entries:
                key = fig.key(e)
                b = choice[(name, key)][0]
                cs = colors[(name, key)]
                px = [[declared[b].index(cs[(r, c)]) + 1 if cs.get((r, c)) in declared[b] else 0
                       for c in range(8)] for r in range(8)]
                k = (e.bank, e.addr)
                if screen.entry_pixels.get(k, px) != px:
                    raise design.DesignError(
                        "%s: %s entry %d (tile %s) was given other pixels before"
                        % (screen.name, pose.label, e.index, redraw.label(key))
                    )

                screen.entry_pixels[k] = px
                screen.companion_entries.add(k)
                if screen.entry_palette.get(k, b) != b:
                    raise design.DesignError(
                        "%s: %s entry %d is painted %s, its tile wants %s"
                        % (screen.name, pose.label, e.index, screen.entry_palette[k], b)
                    )

                if k not in screen.entry_palette:
                    poses.paint(screen, b, [e])

    # each frame's companions: the pixels it shows from a tile whose own sprite lacks their color
    frames = {}
    shown = set()
    for fig in figures.values():
        shown |= set(fig.poses)
    for f in sorted(shown):
        whole = redraw.Figure(screen, group, [f]).poses[f]
        by_pal = collections.defaultdict(dict)
        for y in range(whole.height):
            for x in range(whole.width):
                src = whole.source[y][x]
                if not src:
                    continue
                n, r, c = src
                e = whole.entries[n]
                o = owner.get((e.bank, e.addr))
                if o is None:
                    continue
                key = o[1].key(e)
                rgb = colors[(o[0], key)].get((r, c))
                b, comps = choice[(o[0], key)]
                if rgb is None or rgb in declared[b]:
                    continue
                cp = next(c for c, got in comps if rgb in got)
                by_pal[(cp, (e.tile, r, c) in apart)][(x, y)] = declared[cp].index(rgb) + 1

                # the companion sits after the game's sprites: an entry after this one must not cover the pixel
                for m in range(n + 1, len(whole.entries)):
                    ax, ay = whole.at[m]
                    if ax <= x < ax + 8 and ay <= y < ay + 8:
                        em = whole.entries[m]
                        attr = whole.figure.rom.u8(em.bank, em.addr + 3)
                        rr, cc = y - ay, x - ax
                        rr, cc = (7 - rr if attr & 0x40 else rr), (7 - cc if attr & 0x20 else cc)
                        # what the entry draws after painting: a pixel it hands to a companion is clear
                        drawn = screen.entry_pixels.get((em.bank, em.addr)) or whole.figure.pixels[whole.figure.key(em)]
                        if drawn[rr][cc]:
                            raise design.DesignError(
                                "%s: pose %d:%d, entry %d covers a companion pixel at %d,%d"
                                % (screen.name, group, f, m, x, y)
                            )

        windows = []
        for (cp, _), px in sorted(by_pal.items()):
            done = set()
            for wx, wy in cover(px):
                mine = {q: v for q, v in px.items() if q not in done and wx <= q[0] < wx + 8 and wy <= q[1] < wy + 8}
                done |= set(mine)
                windows.append(dict(px=mine, pal=cp, under={whole.source[y][x][0] for x, y in mine}))

        windows.sort(key=lambda w: -len(w["px"]))  # a full OAM drops the last ones
        frames[f] = dict(entries=[(e.bank, e.addr) for e in whole.entries], at=list(whole.at),
                         tops=[a[1] for a in whole.at], windows=windows)

    place(frames, held=held, rows=rows, alone=alone)
    screen.companions = dict(group=group, frames=frames, most=most, unseen=set(unseen), behind=behind,
                             kinds={**{f: OVER for f in over}, **{f: UNDER for f in under}, **{f: LAST for f in last}})
    screen.painted = (figures, color_at)  # for the checks: every pixel's color as the design wants it

    kinds = collections.Counter((b, tuple(c for c, _ in cs)) for b, cs in choice.values())
    tiles = {tuple(map(tuple, w["grid"])) for d in frames.values() for w in d["windows"]}
    return [
        "%s companions: %d tiles by palettes %s; %d windows over %d frames, %d distinct tiles"
        % (screen.name, len(choice), ", ".join("%s+%s %d" % (b, "/".join(c) or "-", n) for (b, c), n in
                                                 sorted(kinds.items())),
           sum(len(d["windows"]) for d in frames.values()), len(frames), len(tiles))
    ]


def _final(rom, changes, bank, addr, k):
    off = bank * 0x4000 + addr - 0x4000 if addr >= 0x4000 else addr
    return changes.get(off + k, rom.u8(bank, addr + k))


def build(rom, screens, entry_slot, changes):
    """Anchors, tile numbers, palette slots and records for every state with companions. Sets each such screen's
    companion_tiles {tile number: pixels} (written to bank 1 at the load), companion_slots and companion_expect.
    -> (companion_data.inc text, report lines)"""
    owned, _, _ = sprites.owners(rom)
    by_state = collections.defaultdict(set)
    for key, states in owned.items():
        for st in states:
            by_state[st].add(key)
    groups = rom.group_frames()
    index, text, report = ["CompanionIndex:\n"], [], []
    page = [FIRST_PAGE]
    heads = []
    for st in range(64):
        s = screens.get(st)
        comp = getattr(s, "companions", None) if s is not None else None
        if not comp:
            heads.append("    dw 0\n")
            continue
        heads.append("    dw Comp_%d\n" % st)
        mine = by_state[st]

        def shape_of(bank, entries, anyway=False):
            """a frame's entries as (tile, attribute bits, x, y from the first's), or None if the state draws none"""
            out = []
            for a in entries:
                if (bank, a) not in mine and not anyway:
                    return None
                out.append((_final(rom, changes, bank, a, 2), _final(rom, changes, bank, a, 3) & 0x68,
                            (rom.u8(bank, a + 1) - rom.u8(bank, entries[0] + 1)) & 0xFF,
                            (rom.u8(bank, a) - rom.u8(bank, entries[0])) & 0xFF))
            return tuple(out)

        home = groups[comp["group"]][0]
        frame_of = {shape_of(home, [a for _, a in d["entries"]], anyway=True): f for f, d in comp["frames"].items()}

        def around(f, j):
            """frame f's companions, from its entry j"""
            d = comp["frames"][f]
            return {
                (w["x"] - d["at"][j][0], w["y"] - d["at"][j][1], w["pal"], w["hf"], str(w["grid"]))
                for w in d["windows"]
            }

        # every frame of every group the state draws, by its shape; all of the figure's own group, since the survey
        # may never have seen some of them drawn (Fire's 3:81, 82)
        where = collections.defaultdict(set)  # (tile, attr & $68) -> (shape, index) showing it
        for g, (bank, _, addrs) in groups.items():
            for f, a in enumerate(addrs):
                if g == comp["group"] and f in comp["unseen"]:
                    continue
                sh = shape_of(bank, rom.frame_entries(bank, a), anyway=g == comp["group"])
                if sh:
                    for i, (t, at, _, _) in enumerate(sh):
                        where[(t, at)].add((sh, i))

        def anchor(sh):
            """-> (entry index, OAM byte offset of a second entry to check or 0, its tile): the first entry whose tile
            and flips no other shape shows (but with the same companions around it), or failing that one with a second
            entry the others don't have there"""
            for j, (t, at, _, _) in enumerate(sh):
                if sum(1 for u in sh if u[:2] == (t, at)) > 1:
                    continue
                others = [(o, i) for o, i in where[(t, at)] if o != sh
                          and not (o in frame_of and around(frame_of[o], i) == around(frame_of[sh], j))]
                if not others:
                    return j, 0, 0
                for m in sorted(range(len(sh)), key=lambda m: abs(m - j)):
                    off = m - j
                    if m != j and -31 <= off <= 31 and all(
                            not 0 <= i + off < len(o) or o[i + off][0] != sh[m][0] for o, i in others):
                        return j, 4 * off, sh[m][0]

            return None

        # palette slots: the state's own for a declared palette, a floating one's fallback (marked), or a slot no
        # entry of the state uses
        used = {entry_slot[k] for k in mine if k in entry_slot}
        names = floats.names(s)
        slots, s.companion_slots = {}, set()
        for d in comp["frames"].values():
            for w in d["windows"]:
                p = w["pal"]
                if p in slots:
                    continue
                if p in names:
                    slots[p] = floats.fallback_slots(s)[p] | floats.FLOAT_MARK
                    continue
                cs = floats.colors_of(s, p)
                found = [n for n, c in enumerate(s.obj_colors) if n in used and list(c[1:]) == list(cs)]
                if found:
                    slots[p] = found[0]
                    continue
                free = [n for n in range(8) if n not in used and n not in s.companion_slots]
                if not free:
                    raise design.DesignError("%s: no OBJ slot is free for the companions' %s" % (s.name, p))
                slots[p] = free[-1]
                s.obj_colors[free[-1]] = [0] + list(cs)
                s.companion_slots.add(free[-1])

        # tile numbers: none a sprite or a mark of the state shows from bank 1, none the background reads there
        bg = sprites.bg_bank1_tiles(s)
        import attrs  # attrs imports this module's users; late to keep the import order simple

        marks = {n for n, _ in attrs.over_numbers(s).values()}
        free = [n for n in list(range(0x00, 0x80)) + list(range(0x80, 0x100))
                if n not in s.obj_bank1 and n not in marks and (n < 0x80 or n not in bg)]
        number = {}
        s.companion_tiles = {}
        for d in comp["frames"].values():
            for w in d["windows"]:
                t = tuple(map(tuple, w["grid"]))
                if t not in number:
                    if not free:
                        raise design.DesignError("%s: no free bank-1 sprite tile for a companion" % s.name)
                    number[t] = free.pop(0)
                    s.companion_tiles[number[t]] = [list(r) for r in t]

        # records: per anchor tile, its shapes chained
        group = comp["group"]
        bank = groups[group][0]
        records, expect, done = [], [], set()
        for f, d in sorted(comp["frames"].items()):
            if not d["windows"]:
                continue
            sh = shape_of(bank, [a for _, a in d["entries"]], anyway=True)
            found = anchor(sh)
            if found is None:
                raise design.DesignError("%s: pose %d:%d has no entry to find it by" % (s.name, group, f))
            j, check, check_tile = found
            ax, ay = (v + by for v, by in zip(d["at"][j], getattr(s, "nudged", {}).get(d["entries"][j], (0, 0))))
            body, few = [], 0
            for w in d["windows"]:
                dy, dx = w["y"] - ay, w["x"] - ax
                if not (-127 <= dy <= 127 and -128 <= dx <= 127):
                    raise design.DesignError("%s: pose %d:%d, a companion too far from its anchor" % (s.name, group, f))
                attr = slots[w["pal"]] | 0x08 | (0x20 if w["hf"] else 0)
                body.append((dy & 0xFF, dx & 0xFF, number[tuple(map(tuple, w["grid"]))], attr))
                few += len(w["px"]) <= FEW

            tail = ()
            if comp["kinds"].get(f) == LAST:
                # companion.asm counts the sprites of the lines they color (Crowded)
                shown = [w["y"] + r for w in d["windows"] for r, row in enumerate(w["grid"]) if any(row)]
                lines = max(shown) + 1 - min(shown)
                if lines > CROWD_LINES or len(body) > 2 or len(sh) > 8:
                    raise design.DesignError(
                        "%s: pose %d:%d, its companions want too much of Crowded" % (s.name, group, f)
                    )
                tail = (min(shown) - ay & 0xFF, sum(1 << n for n in d["windows"][-1]["under"]))

            key = (sh[j][:2], check, check_tile, str(body))
            if key in done:
                continue  # another pose with the same figure
            done.add(key)
            for bit in (0, BEHIND) if comp["behind"] else (0,):
                drawn = [(dy, dx, n, attr | bit) for dy, dx, n, attr in body]
                kind = comp["kinds"].get(f, 0)
                if kind == LAST:
                    kind |= lines << 4
                    if any(t != rom.u8(bank, a + 2) for (t, *_), (_, a) in zip(sh, d["entries"])):
                        kind |= MOVED
                if kind & LAST or few == len(drawn) or LAST not in comp["kinds"].values():
                    few = 0

                # the windows come fullest first (paint)
                parts = [
                    (len(drawn) - few, kind | (MORE if few else 0), 4 * j + 2, len(sh)),
                    (few, 0, 0, 0),
                ][: 2 if few else 1]
                records.append((sh[j][0], sh[j][1] | bit, drawn, f, check, check_tile, parts, tail))
                expect.append(dict(frame=f, anchor=[sh[j][0], sh[j][1] | bit], index=j, check=[check, check_tile],
                                   companions=[list(b) for b in drawn],
                                   second=tail[1] if tail and len(drawn) == 2 else 0))

        s.companion_expect = expect

        # the anchor table (tile -> its first shape, 0 for none), its page's next page the shapes' pointers
        chain = collections.defaultdict(list)
        for k, (t, *_) in enumerate(records):
            chain[t].append(k + 1)
        table = [0] * 256
        for t, ks in chain.items():
            table[t] = ks[0]
        index.append("Comp_%d:\n    db HIGH(CompAnchors_%d), %d\n" % (st, st, comp.get("most", 1)))
        size = 256 + 2 * len(records) + sum(4 + 4 * len(r[6]) + 4 * len(r[2]) + len(r[7]) for r in records)
        text.append('SECTION "CompAnchors_%d", ROMX[$%04X], BANK[DX_OVERLAY_BANK]\nCompAnchors_%d:\n'
                    % (st, page[0] << 8, st))
        page[0] += (size + 255) // 256
        if page[0] > 0x80:
            raise design.DesignError("companions: no room left in the overlay bank for %s" % s.name)
        text.append("".join("    db " + ", ".join("%d" % v for v in table[i:i + 16]) + "\n" for i in range(0, 256, 16)))
        text.append("".join("    dw CompShape_%d_%d\n" % (st, k + 1) for k in range(len(records))))
        for k, (t, at, body, f, check, check_tile, parts, tail) in enumerate(records):
            later = chain[t][chain[t].index(k + 1) + 1:]
            text.append("CompShape_%d_%d:  ; pose %d:%d\n    db $%02X, $%02X, $%02X, %d\n"
                        % (st, k + 1, group, f, at, check & 0xFF, check_tile, later[0] if later else 0))
            for head in parts:
                text.append("    db %d, %d, %d, %d\n" % head)
                text.append("".join("    db $%02X, $%02X, $%02X, $%02X\n" % b for b in body[: head[0]]))
                body = body[head[0]:]
            if tail:
                text.append("    db $%02X, $%02X\n" % tail)

        report.append("%s: %d companion records, %d tiles (%s), palette slots %s"
                      % (s.name, len(records), len(number), " ".join("%02X" % n for n in sorted(s.companion_tiles)),
                         ", ".join("%s %d" % (p, v & 7) for p, v in sorted(slots.items()))))

    # the index and each state's header in companion.asm's section; each state's tables in a page of their own
    return "CompanionIndex:\n" + "".join(heads) + "".join(index[1:]) + "".join(text), report
