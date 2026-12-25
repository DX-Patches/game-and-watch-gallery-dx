#!/usr/bin/env python3
"""Build Game & Watch Gallery DX from the original ROM.

usage: build.py ORIGINAL_ROM [OUTDIR]     (default OUTDIR: project-data/gwg1/build)
Writes gwg1-dx.gbc plus gwg1-dx.ips / gwg1-dx.bps patches against the original ROM.
"""

import json, os, subprocess, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "tools", "dx"))
import companions, designs, floats, overlay, romdata, sprites
import attrs
import lockout, patchfmt
from rombuild import db, fix_checksums, rle, tile_bytes

BASE_CRC = 0x9E6CDC96
# what anything but a Game Boy Color shows instead of the game
LOCKOUT = [
    "GAME & WATCH GALLERY", "DX", "", "", "THIS GAME ONLY PLAYS", "", "ON A GAME BOY COLOR."
]
NEW_SIZE = 0x80000
FIRST_BANK = 16
# bytes kept free at the start of each data bank for the engine code and the overlay's match tables (0xF9D)
ENGINE_ROOM = 0x1080
STATES = 64  # the state numbers a bank's index covers (the game has 58)
INDEX_ROOM = 2 * STATES + 127  # the index, on a 128-byte boundary
# per state (n, r) for the engine's LoadPad: they bring its load to a fixed length (tools/load_pad.py)
LOAD_PAD_FILE = os.path.join(HERE, "load_pad.json")
LOAD_PAD = (
    {int(k): tuple(v) for k, v in json.load(open(LOAD_PAD_FILE)).items()}
    if os.path.exists(LOAD_PAD_FILE)
    else {}
)


def palette_bytes(s):
    """64 BG bytes then 64 OBJ bytes, as the palette data ports take them"""
    return bytes(
        b
        for pals in (s.bg_colors, s.obj_colors)
        for p in pals
        for c in p
        for b in (c & 255, c >> 8)
    )


def sprite_slots(s):
    """-> {tile: [slots for OBP0, slots for OBP1]}: the OBJ slots the entries that draw the tile
    have in this state (more than one when the design painted single entries)"""
    out = {}
    for (tile, obp), slots in sorted(s.tile_slots.items()):
        out.setdefault("%02X" % tile, [[], []])[obp] = slots
    return out


def bank1_writes(s):
    """-> [(VRAM address, 8x8 indexes)] the engine writes to bank 1 for a state: re-indexed and
    stamped background tiles, then the sprite tiles of sprites.bank1_tiles, the companions', the
    shaped cell sprites' (floats.py) and the overlay's"""
    own = attrs.own_tiles(s)
    return (
        [(attrs.tile_address(n), px) for n, px in sorted(s.bank1.items()) if n not in own]
        + [(0x8000 + t * 16, px) for t, (_, px, _, _) in sorted(s.obj_bank1.items())]
        + [(0x8000 + t * 16, px) for t, px in sorted(getattr(s, "companion_tiles", {}).items())]
        + [(0x8000 + t * 16, px) for t, px in sorted(getattr(s, "cell_tiles", {}).items())]
        + [(0x8000 + t * 16, px) for t, px in sorted(getattr(s, "overlay_tiles", {}).items())]
    )


def state_asm(state, s):
    """-> (assembly text, size) for one state's record and data"""
    writes = bank1_writes(s)
    if attrs.own_tiles(s) and not writes:
        sys.exit("%s: the marks' tiles need the state's full tile copy in bank 1" % s.name)

    attr = rle(bytes(v for row in s.attr for v in row))
    window = b""
    if state in romdata.WINDOW_COPY:
        src, count = romdata.WINDOW_COPY[state]
        window = rle(
            bytes(s.attr[(src - 0x9800 + k) // 32][(src - 0x9800 + k) % 32] for k in range(count))
        )

    pals = palette_bytes(s)
    # cells that show bank 1 tiles other than stamps
    cells = [(x, y) for y in range(32) for x in range(32) if s.attr[y][x] & 8 and (x, y) not in s.patches]
    copy = bool(cells)
    if copy and getattr(s, "bank1_complete", False):
        # the design says it writes every tile those cells ever show, so the full copy (several
        # frames of the game's own loader) is left out; the survey must agree
        shown = {f.bgmap()[y][x] for f in s.frames for x, y in cells}
        if not shown <= set(s.bank1):
            sys.exit(
                "%s: bank 1 cells show tiles %s, which the state doesn't write"
                % (s.name, " ".join("%02X" % t for t in sorted(shown - set(s.bank1))))
            )
        copy = False

    extra_labels, extra, extra_size = attrs.state_asm(state, s)
    t = [
        "State_%d:\n    dw Pal_%d, %s, Attr_%d, %s, %s, %s, %s, %d\n    db %d\n"
        % (
            state,
            state,
            "Tiles_%d" % state if writes else "0",
            state,
            "Window_%d" % state if window else "0",
            "Patches_%d" % state if s.patches else "0",
            *extra_labels,
            *LOAD_PAD.get(state, (1, 0)),
        ),
        "Pal_%d:\n%s" % (state, db(pals)),
        "Attr_%d:\n%s" % (state, db(attr)),
    ]

    if window:
        t.append("Window_%d:\n%s" % (state, db(window)))
    if writes:
        # runs of up to 255 tiles, each after its count, then a 0
        t.append("Tiles_%d:\n    db %d\n" % (state, copy))
        for k, (address, px) in enumerate(writes):
            if k % 255 == 0:
                t.append("    db %d\n" % min(255, len(writes) - k))
            t.append("    dw $%04X\n%s" % (address, db(tile_bytes(px))))
        t.append("    db 0\n")

    if s.patches:
        t.append("Patches_%d:\n    db %d\n" % (state, len(s.patches)))
        for (x, y), n in sorted(s.patches.items()):
            t.append("    dw $%04X\n    db $%02X\n" % (0x9800 + y * 32 + x, n))
    t.append(extra)

    return (
        "".join(t),
        17
        + extra_size
        + len(pals)
        + len(attr)
        + len(window)
        + (2 + (len(writes) + 254) // 255 + 18 * len(writes) if writes else 0)
        + (1 + 3 * len(s.patches) if s.patches else 0),
    )


def rack_inc(s):
    """-> rack_data.inc text: per side and number of stars, the code that writes s.racks' 3 rows of 7 attributes from hl
    on (src/racks.asm), unrolled so that every one takes the same time"""
    values = sorted({v for blocks in s.racks.values() for block in blocks for v in block})
    assert len(values) <= 4, "a register per attribute"
    register = dict(zip(values, "bcde"))
    b, c, d, e = (values + [0] * 4)[:4]
    text = ["DEF RACK_BC EQU $%02X%02X\nDEF RACK_DE EQU $%02X%02X\n" % (b, c, d, e)]

    for side, blocks in (("Left", s.racks["left"]), ("Right", s.racks["right"])):
        text.append("    ds ALIGN[4], $FF\nRacks%s:\n" % side)
        # the stars are 0-5; the pointer is picked with three bits
        text += ["    dw Rack%s_%d\n" % (side, min(n, len(blocks) - 1)) for n in range(8)]
        for n, block in enumerate(blocks):
            text.append("Rack%s_%d:\n" % (side, n))
            for k, v in enumerate(block):
                text.append("    ld a, %s\n    ld [hl+], a\n" % register[v])
                if k in (6, 13):
                    text.append("    ld a, l\n    add 32 - 7\n    ld l, a\n    adc h\n    sub l\n    ld h, a\n")
            text.append("    ret\n")

    return "".join(text)


def pack(parts):
    """parts: [(state, text, size)] -> list of banks, each a list of (state, text). A bank keeps
    ENGINE_ROOM bytes for the engine code and INDEX_ROOM for its state index."""
    banks = [[]]
    room = 0x4000 - ENGINE_ROOM - INDEX_ROOM
    for state, text, size in parts:
        if size > room:
            banks.append([])
            room = 0x4000 - ENGINE_ROOM - INDEX_ROOM
        banks[-1].append((state, text))
        room -= size
    return banks


def build(src, out):
    os.makedirs(out, exist_ok=True)
    orig = open(src, "rb").read()
    if zlib.crc32(orig) != BASE_CRC:
        sys.exit("wrong ROM: expected CRC32 %08X" % BASE_CRC)
    rom_path = os.path.join(out, "gwg1-dx.gbc")
    if os.path.exists(rom_path):
        os.remove(rom_path)  # a failed build must not leave a stale ROM to test

    rom = romdata.Rom(orig)
    screens = designs.compile_all(rom)
    entry_slot, slots, groups = sprites.assign_slots(rom, screens)
    open(os.path.join(out, "sprite_slots.txt"), "w").write("\n".join(groups) + "\n")
    banked, moved, bank1_report = sprites.bank1_tiles(rom, screens)
    sprites.moved_slots(rom, screens, entry_slot, moved)
    changes, report = sprites.bake(rom, screens, entry_slot, banked, moved)
    companion_text, companion_report = companions.build(rom, screens, entry_slot, changes)
    open(os.path.join(out, "companion_data.inc"), "w").write(companion_text)
    report += companion_report
    report = slots + bank1_report + report
    owned = {}
    for key, states in sprites.owners(rom)[0].items():
        for state in states:
            owned.setdefault(state, set()).add(key)
    used_slots = {state: {entry_slot[k] for k in keys if k in entry_slot} for state, keys in owned.items()}
    overlay_expect, overlay_report = overlay.build_files(rom, screens, used_slots, out)
    report += overlay_report
    float_text, float_expect = floats.data_inc(screens, entry_slot, owned)
    open(os.path.join(out, "float_data.inc"), "w").write(float_text)
    open(os.path.join(out, "gauge_data.inc"), "w").write(floats.gauge_inc(screens))
    report += [
        "floating colors in %s: %s" % (screens[st].name, ", ".join(sorted(v)))
        for st, v in sorted(float_expect.items())
    ]

    # ROM data a design re-indexes in place (bgstream: tiles the game streams from tables)
    data_changes = {}
    for s in screens.values():
        for offset, value in getattr(s, "rom_changes", {}).items():
            if changes.get(offset, data_changes.get(offset, value)) != value:
                sys.exit(
                    "%s: ROM byte %X is wanted as %02X and as another value"
                    % (s.name, offset, value)
                )
            data_changes[offset] = value

    changes.update(data_changes)
    if data_changes:
        report.append("%d ROM data bytes written by designs" % len(data_changes))

    base = bytearray(orig + b"\xff" * (NEW_SIZE - len(orig)))
    for offset, value in changes.items():
        base[offset] = value
    base_path = os.path.join(out, "base.gb")
    open(base_path, "wb").write(base)

    assert max(screens) < STATES, "a state number past the banks' index"
    parts = [(state,) + state_asm(state, s) for state, s in screens.items()]
    banks = pack(parts)
    last = FIRST_BANK + len(banks) - 1

    # the lockout comes after the data banks, the overlay after it
    assert last + 2 < NEW_SIZE // 0x4000, "no bank left for the overlay"
    heads = romdata.NAMES.index("fire_m")
    heads_bank = next(FIRST_BANK + i for i, states in enumerate(banks) if heads in dict(states))
    open(os.path.join(out, "banks.inc"), "w").write(
        "DEF DX_LAST_BANK EQU %d\nDEF DX_OVERLAY_BANK EQU %d\nDEF RACK_STATE EQU %d\n"
        "DEF HEADS_STATE EQU %d\nDEF HEADS_BANK EQU %d\n"
        % (last, last + 2, romdata.NAMES.index("select"), heads, heads_bank)
    )
    open(os.path.join(out, "rack_data.inc"), "w").write(rack_inc(screens[romdata.NAMES.index("select")]))

    run = lambda *a: subprocess.run(a, check=True)
    srcdir = os.path.join(HERE, "src")
    objs = []
    for i, states in enumerate(banks):
        bank = FIRST_BANK + i
        bdir = os.path.join(out, "bank%d" % bank)
        os.makedirs(bdir, exist_ok=True)
        with open(os.path.join(bdir, "data.inc"), "w") as f:
            # a record pointer per state number, 0 for the states of other banks
            here = {state for state, _ in states}
            f.write("    ds ALIGN[7], $FF\nStateIndex:\n")
            f.write("".join("    dw %s\n" % ("State_%d" % n if n in here else "0") for n in range(STATES)))
            f.write("\n" + "\n".join(text for _, text in states))

        objs.append(os.path.join(out, "engine%d.o" % bank))
        run(
            "rgbasm",
            "-D", "DX_BANK=%d" % bank,
            "-I", bdir,
            "-I", out,
            "-I", srcdir,
            "-o", objs[-1],
            os.path.join(srcdir, "engine.asm"),
        )

    with open(os.path.join(out, "lockout_data.inc"), "w") as f:
        f.write(lockout.data(LOCKOUT))
    objs.append(os.path.join(out, "hooks.o"))
    includes = ["-I", out, "-I", srcdir, "-I", os.path.join(HERE, "..", "tools", "dx")]
    run("rgbasm", *includes, "-o", objs[-1], os.path.join(srcdir, "hooks.asm"))
    attrs.check_hooks(rom)
    objs.append(os.path.join(out, "attrs.o"))
    run("rgbasm", *includes, "-o", objs[-1], os.path.join(srcdir, "attrs.asm"))
    for name in ("overlay", "racks", "float", "companion"):
        objs.append(os.path.join(out, name + ".o"))
        run("rgbasm", *includes, "-o", objs[-1], os.path.join(srcdir, name + ".asm"))
    run("rgblink", "-O", base_path, "-o", rom_path, "-n", os.path.join(out, "gwg1-dx.sym"), *objs)

    built = bytearray(open(rom_path, "rb").read())
    assert len(built) == NEW_SIZE, len(built)
    covered = [hex(i) for i, v in data_changes.items() if built[i] != v]
    assert not covered, "linked code covers ROM data a design placed: %s" % covered[:10]
    fix_checksums(built)
    open(rom_path, "wb").write(built)
    built = bytes(built)

    expected = (
        set(changes)
        | {
            0x101, 0x102, 0x103, 0x143, 0x148, 0x14D, 0x14E, 0x14F,
            0x21D, 0x21E, 0x21F, 0x225, 0x226, 0x227,
        }
        | set(range(0x6B, 0x100))
        | attrs.patched_offsets()
    )
    stray = [i for i in range(len(orig)) if orig[i] != built[i] and i not in expected]
    assert not stray, "the build changed original bytes it should not touch: %s" % [
        hex(i) for i in stray[:10]
    ]

    for ext, make, apply in (
        ("ips", patchfmt.ips, patchfmt.apply_ips),
        ("bps", patchfmt.bps, patchfmt.apply_bps),
    ):
        patch = make(orig, built)
        assert apply(orig, patch) == built, ext + " patch does not reproduce the ROM"
        open(os.path.join(out, "gwg1-dx." + ext), "wb").write(patch)

    json.dump(
        {
            str(state): {
                "name": s.name,
                "attr": s.attr,
                "bg": s.bg_colors,
                "obj": s.obj_colors,
                "sprites": s.sprite_table,
                "sprite_slots": sprite_slots(s),
                "bank1": sorted(s.bank1),
                # tile number: [bank-0 tile bytes it copies, bank-1 bytes, that tile, version]
                "obj_bank1": {
                    "%02X" % t: [tile_bytes(source).hex(), tile_bytes(px).hex(), "%02X" % n, v]
                    for t, (source, px, n, v) in sorted(s.obj_bank1.items())
                },
                "reloads": {
                    "%02X" % t: [tile_bytes(px).hex() for px in versions]
                    for t, versions in sorted(sprites.reloads(state)[0].items())
                },
                "wide": s.wide,
                "overlay": overlay_expect.get(state),
                **attrs.expect(s),
                **float_expect.get(state, {}),
                "companions": getattr(s, "companion_expect", None),
                "companion_tiles": {
                    "%02X" % t: tile_bytes(px).hex() for t, px in sorted(getattr(s, "companion_tiles", {}).items())
                },
                "cell_tiles": {
                    "%02X" % t: tile_bytes(px).hex() for t, px in sorted(getattr(s, "cell_tiles", {}).items())
                },
                "gauge": getattr(s, "gauge_expect", None),
                "racks": getattr(s, "racks", None),
            }
            for state, s in screens.items()
        },
        open(os.path.join(out, "expect.json"), "w"),
    )

    print("\n".join(report))
    print(
        "built %s  crc32 %08X  data banks %d-%d"
        % (rom_path, zlib.crc32(built), FIRST_BANK, FIRST_BANK + len(banks) - 1)
    )
    return rom_path


if __name__ == "__main__":
    try:
        build(
            sys.argv[1],
            sys.argv[2]
            if len(sys.argv) > 2
            else os.path.join(HERE, "..", "project-data", "gwg1", "build"),
        )
    except designs.design.DesignError as e:  # a design mistake: the message is the whole story
        sys.exit("design error: %s" % e)
    except sprites.SpriteError as e:
        sys.exit("sprite error: %s" % e)
