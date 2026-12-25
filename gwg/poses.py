"""Sprite poses, so a design can say "these frames of that sprite group are Yoshi", or "the left figure of those frames
is Luigi": `entries` finds a pose's metasprite entries, `paint` gives them a palette."""

import collections

import baseline, design, romdata, sprites

_frames = {}
_owned = {}

# x, y: pixel offset from the pose's top-left (its smallest dx and dy over all its entries)
Entry = collections.namedtuple("Entry", "group frame index bank addr x y tile obp")


def _group(group):
    if not _frames:
        _frames.update(baseline.current.rom.group_frames())
    return _frames[group]


def signed(byte):
    return byte - 256 if byte > 127 else byte


def entries(group, frames):
    """-> [Entry] of the metasprite entries in the given frames of a group, in frame order. Use
    x and y to pick a part of the pose:
        [e for e in entries(3, spans((43, 47))) if e.y < 8]       the top 8 rows
        [e for e in entries(3, [64, 65]) if e.x < 16]              the left figure"""
    rom = baseline.current.rom
    bank, _, addrs = _group(group)
    out = []
    for f in frames:
        if f >= len(addrs):
            continue
        found = rom.frame_entries(bank, addrs[f])
        dx = [signed(rom.u8(bank, e + 1)) for e in found]
        dy = [signed(rom.u8(bank, e)) for e in found]
        for n, addr in enumerate(found):
            entry_obp = rom.u8(bank, addr + 3) >> 4 & 1
            out.append(
                Entry(
                    group,
                    f,
                    n,
                    bank,
                    addr,
                    dx[n] - min(dx),
                    dy[n] - min(dy),
                    rom.u8(bank, addr + 2),
                    entry_obp,
                )
            )

    return out


class Painter:
    """paints entries of a metasprite group once each; an entry two poses share must want the same palette"""

    def __init__(self, screen, group):
        self.screen, self.group = screen, group
        self.painted = {}

    def give(self, palette, entries):
        fresh = []
        for e in entries:
            key = (e.bank, e.addr)
            if key in self.painted:
                if self.painted[key] != palette:
                    raise design.DesignError(
                        "%s: pose %d:%d entry %d is %s and %s"
                        % (self.screen.name, e.group, e.frame, e.index, self.painted[key], palette)
                    )
                continue
            self.painted[key] = palette
            fresh.append(e)
        paint(self.screen, palette, fresh)

    def cast(self, palette, frames):
        self.give(palette, entries(self.group, frames))


def paint(screen, palette, found):
    """Gives the entries in `found` (from `entries`) the OBJ palette named `palette`, which the
    screen has declared with obj(). It wins over the palette of the entry's tile. An entry may be
    painted once per screen, and only if the screen's state draws it."""
    if palette not in [name for name, _ in screen.objpals] + [n for n, _, _ in getattr(screen, "floats", [])]:
        raise design.DesignError(
            "%s: paint() names the undeclared palette %s" % (screen.name, palette)
        )
    state = romdata.NAMES.index(screen.name)
    if not _owned:
        _owned.update(sprites.owners(baseline.current.rom)[0])

    for e in {(e.bank, e.addr): e for e in found}.values():
        pose = "pose %d:%d entry %d (tile %02X)" % (e.group, e.frame, e.index, e.tile)
        if state not in _owned.get((e.bank, e.addr), ()):
            raise design.DesignError("%s: %s is never drawn in this state" % (screen.name, pose))
        before = screen.entry_palette.get((e.bank, e.addr))
        if before:
            raise design.DesignError(
                "%s: %s is already painted %s, so %s cannot have it"
                % (screen.name, pose, before, palette)
            )
        screen.entry_palette[(e.bank, e.addr)] = palette


def spans(*ranges):
    """spans((0, 25), 32, (96, 121)) -> every frame number in those inclusive ranges"""
    out = []
    for r in ranges:
        out += range(r[0], r[1] + 1) if isinstance(r, tuple) else [r]
    return out
