"""Bakes CGB OBJ palette numbers into the game's metasprite data.

The game's flip mask (XORed in by the emitter at 00:0927) only touches bits 5-7 of a sprite's
attribute byte, and the original leaves bits 0-3 clear, so the palette number can sit in the ROM
data itself: no per-frame work. Bit 3 (the tile from VRAM bank 1) is baked the same way for entries
a design re-indexes (see bank1_tiles and redraw.py).
"""

import collections, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, os.path.join(HERE, "..", "tools", "dx"))
import render, romdata

USE_FILE = os.path.join(HERE, "data", "sprite_use.json")
RELOAD_FILE = os.path.join(HERE, "data", "reload_use.json")


class SpriteError(Exception):
    pass


def observed_use(rom):
    """-> ({(bank, frame address): states that draw it}, {group: states that draw any of it})"""
    frames = rom.group_frames()
    by_frame = collections.defaultdict(set)
    by_group = collections.defaultdict(set)
    for state, groups in json.load(open(USE_FILE)).items():
        for group, numbers in groups.items():
            bank, _, addresses = frames[int(group)]
            for n in numbers:
                if n >= len(addresses):
                    continue  # a forced state drawing from uninitialized memory
                by_frame[(bank, addresses[n])].add(int(state))
                by_group[int(group)].add(int(state))
    return by_frame, by_group


def owners(rom):
    """-> ({(bank, entry address): states that may draw it}, entries in frames never seen drawn,
    entries in groups never seen drawn). Owners are all states seen drawing anything from the
    entry's group: the trace misses frames, and a state outside the owners would show them in the
    colors of whatever its slot holds."""
    by_frame, by_group = observed_use(rom)
    owned = collections.defaultdict(set)
    every = set()
    drawn = set()
    for group, (bank, _, addresses) in rom.group_frames().items():
        for addr in addresses:
            for entry in rom.frame_entries(bank, addr):
                every.add((bank, entry))
                owned[(bank, entry)] |= by_group.get(group, set())
                if by_frame.get((bank, addr)):
                    drawn.add((bank, entry))

    owned = {key: states for key, states in owned.items() if states}
    return owned, len(set(owned) - drawn), len(every - set(owned))


_use = {}
_reload = {}


def oam_entries(rom, state, dump):
    """-> {OAM number: (bank, entry address)}: the metasprite entry that drew each sprite of a dump
    of `state`, found by matching the frames the state is seen drawing against the OAM. The emitter
    writes a frame's entries to consecutive OAM slots from one base position, with the attribute
    XORed with 0 or $80."""
    if not _use:
        _use.update(json.load(open(USE_FILE)))
    groups = rom.group_frames()
    frames = []
    for group, numbers in _use.get(str(state), {}).items():
        bank, _, addresses = groups[int(group)]
        for n in numbers:
            entries = rom.frame_entries(bank, addresses[n]) if n < len(addresses) else []
            if entries:
                frames.append((bank, entries))

    frames.sort(key=lambda f: -len(f[1]))  # a short frame can repeat the start of a longer one

    oam = [tuple(dump.oam[n * 4 : n * 4 + 4]) for n in range(40)]
    found = {}
    for bank, entries in frames:
        data = [tuple(rom.u8(bank, e + k) for k in range(4)) for e in entries]
        for start in range(41 - len(entries)):
            slots = range(start, start + len(entries))
            if any(n in found for n in slots):
                continue
            y0, x0 = oam[start][0] - data[0][0], oam[start][1] - data[0][1]
            mask = (oam[start][3] ^ data[0][3]) & 0x80
            if all(
                oam[n][:3] == ((dy + y0) & 255, (dx + x0) & 255, t)
                and (oam[n][3] ^ a) & 0xF0 == mask
                for n, (dy, dx, t, a) in zip(slots, data)
            ):
                found.update({n: (bank, e) for n, e in zip(slots, entries)})

    return found


def entry_key(rom, bank, entry):
    """-> (tile, OBP) of a metasprite entry"""
    return rom.u8(bank, entry + 2), rom.u8(bank, entry + 3) >> 4 & 1


def wanted(screen, key, tile, obp):
    """the three OBJ colors a compiled design gives the metasprite entry `key` (bank, address):
    its own palette if the design painted the entry, else the palette of its tile through this
    OBP"""
    if key in screen.entry_colors:
        return screen.entry_colors[key]
    return tuple(screen.obj_colors[(screen.sprite_table[tile] >> (4 * obp)) & 7][1:])


def assign_slots(rom, screens):
    """Give every metasprite entry one slot number that works in every state drawing it (the slot
    holds that state's own colors for the tile). Entries with the same owners and wanted colors are
    one graph vertex; vertices that share a state and want other colors there need different slots.
    Renumbers the compiled `screens`' obj_colors and sprite_table without changing any picture. ->
    ({(bank, entry): slot}, report lines, one line per group of entries)"""
    owned, _, _ = owners(rom)
    groups = collections.defaultdict(list)
    for (bank, entry), states in owned.items():
        tile, obp = entry_key(rom, bank, entry)
        groups[
            tuple(sorted((s, wanted(screens[s], (bank, entry), tile, obp)) for s in states))
        ].append((bank, entry))

    vertices = [dict(signature) for signature in groups]
    entries = list(groups.values())
    where = collections.defaultdict(list)
    for n, v in enumerate(vertices):
        for s in v:
            where[s].append(n)
    edges = [
        {m for s in v for m in where[s] if m != n and vertices[m][s] != v[s]}
        for n, v in enumerate(vertices)
    ]

    slot = {}
    taken = collections.defaultdict(set)
    filled = set()  # filled: (state, slot) pairs that hold colors already
    while len(slot) < len(vertices):
        n = max(
            (m for m in range(len(vertices)) if m not in slot),
            key=lambda m: (len(taken[m]), len(edges[m]), -m),
        )
        free = [c for c in range(8) if c not in taken[n]]
        if not free:
            raise SpriteError(
                "no OBJ slot is free for the entries drawn by states %s (e.g. %02X:%04X): "
                "%d other groups of entries share a state with them and want other colors there, "
                "and they use all 8 slots" % (sorted(vertices[n]), *entries[n][0], len(edges[n]))
            )

        slot[n] = max(free, key=lambda c: (sum((s, c) in filled for s in vertices[n]), -c))
        filled |= {(s, slot[n]) for s in vertices[n]}
        for m in edges[n]:
            taken[m].add(slot[n])

    entry_slot = {entry: slot[n] for n, group in enumerate(entries) for entry in group}

    most = 0
    for state, screen in screens.items():
        screen.tile_slots = {}
        if not where[state]:
            continue

        use = collections.Counter()
        colors = [None] * 8
        tile_slot = {}
        slots_of = collections.defaultdict(set)
        for n in where[state]:
            colors[slot[n]] = [0] + list(vertices[n][state])
            use[slot[n]] += len(entries[n])
            for bank, entry in entries[n]:
                key = entry_key(rom, bank, entry)
                tile_slot[key] = min(tile_slot.get(key, 8), slot[n])
                slots_of[key].add(slot[n])

        # a slot unused here keeps usable colors
        screen.obj_colors = [c or colors[use.most_common(1)[0][0]] for c in colors]

        table = [0] * 256
        for obp in (0, 1):
            seen = sorted(t for t, o in tile_slot if o == obp)
            for t in range(256):
                near = min(seen, key=lambda u: (abs(u - t), u)) if seen else None
                table[t] |= (tile_slot[(near, obp)] if seen else 0) << (4 * obp)

        screen.sprite_table = table
        screen.tile_slots = {key: sorted(slots) for key, slots in slots_of.items()}
        most = max(most, len(use))

    clash = sum(
        len(group) for signature, group in groups.items() if len({c for _, c in signature}) > 1
    )
    details = [
        "slot %d: %4d entries, %d different color sets in states %s, e.g. %02X:%04X tile %02X OBP%d"
        % (
            (
                slot[n],
                len(entries[n]),
                len(set(vertices[n].values())),
                sorted(vertices[n]),
                *entries[n][0],
                *entry_key(rom, *entries[n][0]),
            )
        )
        for n in sorted(
            range(len(vertices)), key=lambda n: (-len(set(vertices[n].values())), -len(entries[n]))
        )
    ]

    return (
        entry_slot,
        [
            "%d of %d metasprite entries are drawn by states that want different colors for their "
            "tile: one slot number per entry, each state keeps its own colors in it "
            "(%d groups of entries; a state uses at most %d of 8 slots)"
            % (clash, len(owned), len(vertices), most)
        ],
        details,
    )


def stable_tile(frames, tile):
    """-> 8x8 indexes of sprite tile `tile` while the state runs, or None if the survey saw it
    change (the game reloads it). The pristine dump counts only when there are no snapshots: an
    init may load sprite tiles after the generic loader."""
    shown = frames[1:] or frames[:1]
    versions = {bytes(f.vram[tile * 16 : tile * 16 + 16]) for f in shown}
    if len(versions) > 1:
        return None
    return shown[0].tile(tile, True)


def reloads(state):
    """-> ({tile: [8x8 indexes of each version]}, {(bank, entry): (settled, moving)}) for the
    sprite tiles the game loads other art into while `state` runs, as tools/reload_use.py recorded
    them: version 0 is the state's own load; settled and moving count the draws of the entry on
    screen per version, away from a reload and during one"""
    if not _reload:
        _reload.update(json.load(open(RELOAD_FILE)))
    data = _reload.get(str(state), {"tiles": {}, "entries": {}})
    tiles = {
        int(t, 16): [render.tile_px(bytes.fromhex(v)) for v in versions]
        for t, versions in data["tiles"].items()
    }
    entries = {
        tuple(int(v, 16) for v in key.split(":")): (
            {int(v): n for v, n in e["settled"].items()},
            {int(v): n for v, n in e["moving"].items()},
        )
        for key, e in data["entries"].items()
    }
    return tiles, entries


def tile_version(state, key, tile, frames):
    """-> (version, 8x8 indexes) that the entry `key` shows of its tile in `state`: version None for
    a tile the game never reloads there. Raises SpriteError when the version is not known for sure."""
    versions, entries = reloads(state)
    if tile not in versions:
        source = stable_tile(frames, tile)
        if source is None:
            raise SpriteError(
                "state %d reloads tile %02X while it runs, and tools/reload_use.py has no record "
                "of it" % (state, tile)
            )
        return None, source

    settled, moving = entries.get(key, ({}, {}))
    where = "entry %02X:%04X (tile %02X) in state %d" % (*key, tile, state)
    if len(settled) != 1:
        raise SpriteError(
            "%s: the game reloads the tile, and the entry was %s, so the version it shows is not "
            "known" % (
                where,
                "seen settled with versions %s" % sorted(settled)
                if settled
                else "never seen on screen away from a reload" + (" (only mid-reload)" if moving else ""),
            )
        )

    (version,) = settled
    return version, versions[tile][version]


def bg_bank1_tiles(screen):
    """-> tile numbers whose bank-1 copy the background of a compiled screen reads: re-indexed and
    stamped tiles (screen.bank1), and tiles that cells selecting bank 1 show (the engine's copy)"""
    shown = {
        frame.bgmap()[y][x]
        for frame in screen.frames
        for y in range(18)
        for x in range(32)
        if screen.attr[y][x] & 8
    }
    return set(screen.bank1) | shown


def bank1_tiles(rom, screens):
    """Sprite tiles shown from VRAM bank 1. An entry with new pixels (screen.entry_pixels) gets attribute bit 3, which
    holds in every state that draws it, so each of those states must hold a tile for it there: the new pixels, or a
    plain copy of its own tile. Bank 1 never changes while a state runs, so some entries move to a tile number of
    their own: one drawn with another version of a reloaded tile than the load's, whose tile number a background uses
    in bank 1, or that a design wants apart (screen.own_tiles). Sets each screen's obj_bank1 {tile number: (the
    version's pixels, pixels in bank 1, its tile, version or None)}. -> (entries that select bank 1, {entry: new tile
    number}, report lines)"""
    owned, _, _ = owners(rom)
    banked = set()
    problems = []
    for state, s in sorted(screens.items()):
        for key in s.entry_pixels:
            if state not in owned.get(key, ()):
                problems.append(
                    "%s gives %02X:%04X new pixels, but never draws it" % (s.name, *key)
                )
            banked.add(key)

    need = {}  # entry -> {state: (tile, version, source pixels, bank-1 pixels)}
    for key in sorted(banked):
        tile, _ = entry_key(rom, *key)
        need[key] = {}
        for state in sorted(owned.get(key, ())):
            s = screens[state]
            try:
                version, source = tile_version(state, key, tile, s.frames)
            except SpriteError as e:
                problems.append("%s: %s" % (s.name, e))
                continue

            pixels = s.entry_pixels.get(key, source)
            # a companion sprite (companions.py) draws the pixels an entry it covers leaves clear;
            # a design may fill see-through pixels or clear opaque ones that it names
            # (screen.opaque_fills and screen.clears, {entry: {(r, c)}}) or move the entry (redraw.nudge)
            fills = getattr(s, "opaque_fills", {}).get(key, ())
            clears = getattr(s, "clears", {}).get(key, ())
            redrawn = key in getattr(s, "companion_entries", ()) or key in getattr(s, "nudged", ())
            if not redrawn and any(
                (a == 0) != (b == 0) and (r, c) not in (fills if a == 0 else clears)
                for r, (ra, rb) in enumerate(zip(source, pixels))
                for c, (a, b) in enumerate(zip(ra, rb))
            ):
                problems.append(
                    "%s: entry %02X:%04X (tile %02X) changes which pixels are transparent"
                    % (s.name, *key, tile)
                )

            need[key][state] = (tile, version, source, pixels)

    # sprite tiles 80-FF are the background's tiles 80-FF in VRAM
    bg = {state: bg_bank1_tiles(s) for state, s in screens.items()}

    def background_has(slot, state, need):
        s, (_, _, source, pixels) = screens[state], need
        return slot >= 0x80 and slot in bg[state] and (slot in s.bank1 or pixels != source)

    reloaded = {k for k, by in need.items() if any(v[1] not in (None, 0) for v in by.values())}
    crowded = {
        k
        for k, by in need.items()
        if any(background_has(n[0], state, n) for state, n in by.items())
    }
    moving = reloaded | crowded | {k for s in screens.values() for k in getattr(s, "own_tiles", ())}

    for s in screens.values():
        s.obj_bank1 = {}
    who = {}  # (state, tile number) -> the entry that put it there

    def put(slot, key, state, need):
        s = screens[state]
        tile, version, source, pixels = need
        where = "%02X:%04X (tile %02X)" % (*key, tile)
        if slot in s.obj_bank1 and s.obj_bank1[slot][1:] != (pixels, tile, version):
            problems.append(
                "%s: entries %02X:%04X and %s draw tile %02X from bank 1 with different pixels"
                % (s.name, *who[(state, slot)], where, slot)
            )
            return

        if background_has(slot, state, need):
            problems.append(
                "%s: entry %s needs bank-1 tile %02X, which the background uses there"
                % (s.name, where, slot)
            )

        s.obj_bank1[slot] = (source, pixels, tile, version)
        who[(state, slot)] = key

    for key in sorted(set(need) - moving):
        for state, n in need[key].items():
            put(n[0], key, state, n)

    # moved entries that need the same copy in every state share a tile number
    groups = collections.defaultdict(list)
    for key in sorted(moving):
        by = need[key]
        groups[tuple(sorted((st, n[0], n[1], str(n[3])) for st, n in by.items()))].append(key)
    moved = {}
    for signature, keys in sorted(groups.items()):
        states = [st for st, *_ in signature]
        free = [
            t
            for t in range(256)
            if all(
                t not in screens[st].obj_bank1 and (t < 0x80 or t not in bg[st])
                for st in states
            )
        ]
        if not free:
            problems.append(
                "no free tile number in bank 1 for entries %s (states %s)"
                % (" ".join("%02X:%04X" % k for k in keys), states)
            )
            continue

        for key in keys:
            moved[key] = free[0]
            for state, n in need[key].items():
                put(free[0], key, state, n)

    if problems:
        raise SpriteError(
            "%d problems with sprite tiles in VRAM bank 1:\n  %s"
            % (len(problems), "\n  ".join(problems[:30]))
        )

    tiles = [v for s in screens.values() for v in s.obj_bank1.values()]
    copies = sum(source == pixels for source, pixels, _, _ in tiles)
    return banked, moved, [
        "%d sprite entries show tiles from VRAM bank 1: %d tiles in %d states, %d of them plain "
        "copies (the state draws entries that another state re-indexes)"
        % (len(banked), len(tiles), sum(bool(s.obj_bank1) for s in screens.values()), copies)
    ] + (
        [
            "%d of them moved to %d tile numbers of their own (%s): %d show a version of a "
            "reloaded tile other than the state's load, %d a tile number whose VRAM the background "
            "of one of their states uses in bank 1"
            % (len(moved), len(set(moved.values())),
               " ".join("%02X" % t for t in sorted(set(moved.values()))),
               len(reloaded), len(crowded - reloaded))
        ]
        if moved
        else []
    )


def moved_slots(rom, screens, entry_slot, moved):
    """the OBJ slots of moved entries, filed under their new tile number in each state that draws
    them (screen.tile_slots, which the checkers read by the tile a sprite shows)"""
    owned, _, _ = owners(rom)
    for key, tile in moved.items():
        _, obp = entry_key(rom, *key)
        for state in owned[key]:
            slots = screens[state].tile_slots
            slots[(tile, obp)] = sorted(set(slots.get((tile, obp), [])) | {entry_slot[key]})


def bake(rom, screens, entry_slot, banked=(), moved=None):
    """-> ({file offset: new byte}, report lines). Every state that draws an entry must find in
    the entry's attribute slot the colors it wants for the tile. Entries in `banked` also get bit 3
    (their tile from VRAM bank 1), and entries in `moved` {entry: tile number} a new tile byte."""
    owned, unseen, unowned = owners(rom)
    changes = {}
    conflicts = []
    for (bank, entry), states in owned.items():
        tile, obp = entry_key(rom, bank, entry)
        slot = entry_slot[(bank, entry)]
        bad = [
            s
            for s in sorted(states)
            if tuple(screens[s].obj_colors[slot][1:])
            != wanted(screens[s], (bank, entry), tile, obp)
        ]

        if bad:
            conflicts.append(
                "%02X:%04X tile %02X slot %d: states %s do not hold the colors they want "
                "for the tile" % (bank, entry, tile, slot, bad)
            )
            continue

        vram_bank = 8 if (bank, entry) in banked else 0
        # a floating palette's entry (floats.py): bit 4 marks it for the engine
        mark = 0x10 if any((bank, entry) in getattr(screens[s], "entry_float", {}) for s in states) else 0
        changes[romdata.off(bank, entry + 3)] = rom.u8(bank, entry + 3) | slot | vram_bank | mark
        if (bank, entry) in (moved or {}):
            changes[romdata.off(bank, entry + 2)] = moved[(bank, entry)]

    if conflicts:
        raise SpriteError(
            "%d sprite entries are shared by states that disagree about their palette:\n  %s"
            % (len(conflicts), "\n  ".join(conflicts[:30]))
        )

    return changes, [
        "%d sprite entries patched, %d of them in frames never seen drawn, "
        "%d in groups never seen drawn (left on palette 0)" % (len(changes), unseen, unowned)
    ]
