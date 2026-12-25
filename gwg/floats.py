"""Colors beyond the eight palettes of each kind (the engine side is src/float.asm).

Floating OBJ palettes: a design declares a palette past the eight with palette(), paints entries
with it like any other, and names its fallback, one of the screen's own palettes. Its entries go
into the fallback's slot with OAM bit 4 set (the DMG palette bit, unused in color mode). Each
frame the engine gives the floating palette a slot the frame's other sprites leave free (one no
fixed entry of the state uses, or one of the `lenders` whose figure is away) and points its
entries there; with no slot free, they show in the fallback.

    floats.palette(fire, "saddle", "#10a828 #e82010 #000000", fallback="luigi")
    floats.lenders(fire, ["dkjr", "vest"])

Cell sprites: a sprite over a map cell that shows the game's own tile there in an OBJ palette's
colors (its color 0 is clear, so the cell's own color 0 shows through). The tile must lie at
$8800-$8FFF, where background and sprites share tile numbers.

    floats.cell_sprite(fire, (0, 17), 0xEF, "mario")

Queue attributes: when the game's VBlank queue writes `tile` at a map address, its `cells`
(across) get BG palette `slot` and that slot gets `colors` (a slot nothing else shows meanwhile).

    floats.queue_attr(fire, 0x9925, 0x30, 4, 7, [GRASS, GRASS, LEAF, BLACK], gate=(0xC115, 3))

The engine walks the queue only while the game byte at gate[0] is at least gate[1] (Fire: three
misses), so the walk costs nothing in play.
"""

import design, pal

FLOAT_MARK = 0x10
VRAM_BANK1 = 0x08  # OAM attribute: the sprite's tile from VRAM bank 1


def palette(screen, name, colors, fallback):
    """a floating OBJ palette: three colors, shown in `fallback`'s colors when no slot is free"""
    if any(n == name for n, _ in screen.objpals):
        raise design.DesignError("%s: %s is a fixed palette already" % (screen.name, name))
    if not hasattr(screen, "floats"):
        screen.floats = []
    if len(screen.floats) == 2:
        raise design.DesignError("%s: the engine places at most two floating palettes" % screen.name)
    screen.floats.append((name, [pal.rgb555(c) for c in colors.split()], fallback))


def lenders(screen, names):
    """the fixed palettes whose slots a floating one may take while no entry of theirs shows"""
    screen.float_lenders = list(names)


def cell_sprite(screen, cell, tile, palette, shape=None, dx=0, dy=0, watch=None):
    """shape: 8 rows of 8 indexes (0 clear, 1-3 the palette's colors) for a sprite that shows a
    tile of its own from bank 1 (data_inc gives it a number no sprite of the state uses there)
    instead of the cell's tile, dx pixels right of and dy lines below the cell's corner. Its record
    still waits for the cell to show `tile`, or for the byte at address `watch` to equal `tile`
    (a game variable that changes in the frame before the map does), or watch = (address, value)."""
    if shape is None and not 0x80 <= tile <= 0xFF:
        raise design.DesignError("%s: a cell sprite's tile must lie at $8800-$8FFF" % screen.name)
    if shape is not None:
        shape = tuple(tuple(r) for r in shape)
        if len(shape) != 8 or any(len(r) != 8 or not set(r) <= {0, 1, 2, 3} for r in shape):
            raise design.DesignError("%s: a cell sprite's shape is 8 rows of 8 indexes 0-3" % screen.name)
    screen.cell_sprites = getattr(screen, "cell_sprites", []) + [(cell, tile, palette, shape, dx, dy, watch)]


def cell_sprites_last(screen):
    """the state's cell sprites take the OAM's last free entries, after the companions: a line with more
    than ten sprites then drops a cell sprite (one with no pixels on that line, by its placing) instead"""
    screen.cell_sprites_last = True


def cell_sprites_queued(screen):
    """the state's cell sprites go by the tile the VBlank queue writes at their cell when an entry starts
    there, so that they change in the frame the map does, not a frame late"""
    screen.cell_sprites_queued = True


def look_sprite(screen, cell, address, value, palette, shape, dx=0):
    """a cell sprite that waits for a look of a figure whose tiles the game streams in bank 0: for the byte at VRAM
    `address`, in one of the 32-byte blocks the queue writes, to be `value` (the block's looks must differ there)"""
    cell_sprite(screen, cell, value, palette, shape=shape, dx=dx, watch=address)
    cell_sprites_queued(screen)


def gauge(screen, gate, pick, palette, rows):
    """sprites the engine adds while the game byte gate[0] holds gate[1] (src/float.asm Gauges): the byte pick[0]
    masked with pick[1] chooses a row of `rows`, two places each: (x, y, level byte, shapes), x and y in screen
    pixels, shapes the 8x8 drawings (0 clear, 1-3 the palette's colors) shown for the level byte's 5, 10 and 15"""
    if len(rows) != pick[1] + 1 or any(len(r) != 2 for r in rows):
        raise design.DesignError("%s: a gauge has two places in each row its pick byte can choose" % screen.name)
    screen.gauge = (gate, pick, palette, rows)


def queue_attr(screen, at, tile, cells, slot, colors, gate):
    rules = getattr(screen, "queue_attrs", [])
    if rules and rules[0][3:] != (slot, colors, gate):
        raise design.DesignError("%s: the queue's attributes share one slot, its colors and the gate" % screen.name)
    screen.queue_attrs = rules + [(at, tile, cells, slot, colors, gate)]


def names(screen):
    """{floating palette: its fallback}"""
    return {n: fb for n, _, fb in getattr(screen, "floats", [])}


def colors_of(screen, name):
    for n, cs in screen.objpals:
        if n == name:
            return cs
    for n, cs, _ in getattr(screen, "floats", []):
        if n == name:
            return cs
    raise KeyError(name)


def slot_of(s, colors):
    """the compiled screen's OBJ slot holding these three colors"""
    for slot, cs in enumerate(s.obj_colors):
        if list(cs[1:]) == list(colors):
            return slot
    raise design.DesignError("%s: no OBJ slot holds %s" % (s.name, colors))


def fallback_slots(s):
    """{floating palette: the compiled screen's slot of its fallback}"""
    return {n: slot_of(s, colors_of(s, fb)) for n, _, fb in getattr(s, "floats", [])}


def plan(s, entry_slot, owned):
    """-> the state's floating palettes after the slots are assigned: ({fallback slot: colors},
    the order free slots are taken in), or None. owned: the metasprite entries the state draws."""
    floats = getattr(s, "floats", [])
    if not floats:
        return None
    fallback = fallback_slots(s)
    for key, name in getattr(s, "entry_float", {}).items():
        if entry_slot[key] != fallback[name]:
            raise design.DesignError(
                "%s: an entry painted %s went to OBJ slot %d, not its fallback's %d"
                % (s.name, name, entry_slot[key], fallback[name])
            )

    if len(set(fallback.values())) < len(fallback):
        raise design.DesignError("%s: two floating palettes fall back to one slot" % s.name)
    by_slot = {fallback[n]: cs for n, cs, _ in floats}
    fixed = {entry_slot[k] for k in owned if k not in getattr(s, "entry_float", {})}

    # the companions' slot (companions.build) holds their colors whenever the figure shows
    taken = fixed | getattr(s, "companion_slots", set()) | getattr(s, "cell_slots", set())
    spare = [slot for slot in range(8) if slot not in taken and slot not in by_slot]
    lend = [slot_of(s, colors_of(s, n)) for n in getattr(s, "float_lenders", [])]
    if any(slot in by_slot for slot in lend):
        raise design.DesignError("%s: a lender is a floating palette's fallback" % s.name)
    return by_slot, spare + [slot for slot in lend if slot not in spare]


def data_inc(screens, entry_slot, owned):
    """-> (float_data.inc text, {state: what the checkers need}). owned: {state: its entries}"""
    index, text, expect = [], [], {}
    for state in range(64):
        s = screens.get(state)
        parts = ["0", "0", "0"]
        if s is None:
            index.append("0")
            continue
        info = {}
        sprites = getattr(s, "cell_sprites", [])
        if sprites:
            parts[0] = "FloatSprites_%d" % state
            if len(sprites) > 0x3F:
                raise design.DesignError("%s: more than 63 cell sprites" % s.name)
            flags = 0x80 * getattr(s, "cell_sprites_last", False) | 0x40 * getattr(s, "cell_sprites_queued", False)
            text.append("FloatSprites_%d:\n    db $%02X\n" % (state, flags | len(sprites)))
            info["cell_sprites"] = []

            # shaped sprites' tiles: bank-1 numbers 00-7F (the background never reads them) that no
            # sprite, companion or mark of the state uses there; alike shapes share one
            taken = set(s.obj_bank1) | set(getattr(s, "companion_tiles", {}))
            free = [n for n in range(0x80) if n not in taken]
            s.cell_tiles, number = {}, {}
            for _, _, _, shape, _, _, _ in sprites:
                if shape is not None and shape not in number:
                    if not free:
                        raise design.DesignError("%s: no free bank-1 sprite tile for a cell sprite" % s.name)
                    number[shape] = free.pop(0)
                    s.cell_tiles[number[shape]] = [list(r) for r in shape]

            # a palette no slot holds gets one no entry or companion of the state uses
            used = {entry_slot[k] for k in owned.get(state, ()) if k in entry_slot}
            used |= getattr(s, "companion_slots", set())
            s.cell_slots = set()

            def cell_slot(name):
                try:
                    return slot_of(s, colors_of(s, name))
                except design.DesignError:
                    pass
                free = [n for n in range(8) if n not in used and n not in s.cell_slots]
                if not free:
                    raise design.DesignError("%s: no OBJ slot is free for the cell sprites' %s" % (s.name, name))
                s.obj_colors[free[-1]] = [0] + list(colors_of(s, name))
                s.cell_slots.add(free[-1])
                return free[-1]

            before = None
            for (x, y), tile, name, shape, dx, dy, watch in sprites:
                slot = cell_slot(name)
                watch, value = watch if isinstance(watch, tuple) else (watch, tile)
                if shape is None:
                    oam = [16 + 8 * y + dy, 8 + 8 * x + dx, tile, slot]
                else:
                    oam = [16 + 8 * y + dy, 8 + 8 * x + dx, number[shape], slot | VRAM_BANK1]
                # address 0: the cell (or game byte) the record before read, which the engine reads once
                at = watch or 0x9800 + 32 * y + x
                text.append(
                    "    dw $%04X\n    db $%02X, %d, %d, $%02X, $%02X\n" % (0 if at == before else at, value, *oam)
                )
                before = at
                info["cell_sprites"].append({"cell": [x, y], "tile": "%02X" % tile, "oam": oam})

        rules = getattr(s, "queue_attrs", [])
        if rules:
            parts[1] = "FloatRules_%d" % state
            slot, colors, (gate, least) = rules[0][3:]
            text.append("FloatRules_%d:\n    dw $%04X\n    db %d, %d\n" % (state, gate, least, len(rules)))
            for at, tile, cells, _, _, _ in rules:
                text.append("    dw $%04X\n    db $%02X, %d, $%02X\n" % (at, tile, cells, slot))
            rgb = [pal.rgb555(c) for c in colors]
            text.append(
                "    db %d\n    dw %s\n" % (slot, ", ".join("$%04X" % c for c in rgb))
            )
            info["queue_attrs"] = {
                "rules": [["%04X" % at, "%02X" % tile, cells] for at, tile, cells, _, _, _ in rules],
                "gate": ["%04X" % gate, least],
                "slot": slot,
                "colors": rgb,
            }

        p = plan(s, entry_slot, owned.get(state, ()))
        if p:
            by_slot, pref = p
            parts[2] = "FloatPals_%d" % state
            fb = sorted(by_slot) + [0xFF] * (2 - len(by_slot))
            mask = sum(1 << slot for slot in by_slot)
            text.append("FloatPals_%d:\n    db $%02X, $%02X, $%02X\n" % (state, fb[0], fb[1], mask))
            for slot in fb:
                cs = by_slot.get(slot, [0, 0, 0])
                text.append("    dw %s\n" % ", ".join("$%04X" % c for c in cs))
            text.append("    db %s\n" % ", ".join("$%02X" % v for v in (pref + [0xFF] * 8)[:8]))
            for slot in range(8):
                text.append("    dw %s\n" % ", ".join("$%04X" % c for c in s.obj_colors[slot][1:]))
            info["floats"] = {str(slot): cs for slot, cs in sorted(by_slot.items())}
            info["float_order"] = pref

        if parts != ["0", "0", "0"]:
            index.append("Float_%d" % state)
            text.insert(0, "Float_%d:\n    dw %s\n" % (state, ", ".join(parts)))
            expect[state] = info
        else:
            index.append("0")

    head = "FloatIndex:\n" + "".join("    dw %s\n" % v for v in index)
    return head + "".join(text), expect


def gauge_inc(screens):
    """-> gauge_data.inc text for the states with a gauge (floats.gauge); gives its drawings bank-1 tile numbers no
    sprite, companion or cell sprite of the state uses, loaded with the cell sprites' (cell_tiles)"""
    found = [(state, s) for state, s in sorted(screens.items()) if getattr(s, "gauge", None)]
    if len(found) > 1:
        raise design.DesignError(
            "one state may have a gauge: FloatFrame tests GAUGE_STATE alone, to keep the others' timing"
        )
    text = ["DEF GAUGE_STATE EQU %d\n" % (found[0][0] if found else 255), "GaugeStates:\n    db %d\n" % len(found)]
    text += ["    db %d\n    dw Gauge_%d\n" % (state, state) for state, _ in found]
    for state, s in found:
        (gate, value), (pick, mask), palette, rows = s.gauge
        taken = set(s.obj_bank1) | set(getattr(s, "companion_tiles", {})) | set(getattr(s, "cell_tiles", {}))
        free = [n for n in range(0x80) if n not in taken]
        number = {}
        s.cell_tiles = getattr(s, "cell_tiles", {})
        slot = slot_of(s, colors_of(s, palette))
        text.append(
            "Gauge_%d:\n    dw $%04X\n    db $%02X\n    dw $%04X\n    db $%02X\n" % (state, gate, value, pick, mask)
        )

        for row in rows:
            for x, y, level, shapes in row:
                tiles = []
                for shape in shapes:
                    shape = tuple(tuple(r) for r in shape)
                    if shape not in number:
                        if not free:
                            raise design.DesignError("%s: no free bank-1 sprite tile for a gauge" % s.name)
                        number[shape] = free.pop(0)
                        s.cell_tiles[number[shape]] = [list(r) for r in shape]
                    tiles.append(number[shape])
                text.append("    db %d, %d\n    dw $%04X\n    db %s, $%02X\n"
                            % (16 + y, 8 + x, level, ", ".join("$%02X" % n for n in tiles), slot | VRAM_BANK1))

        s.gauge_expect = {"gate": [gate, value], "tiles": sorted(number.values()), "attr": slot | VRAM_BANK1}

    return "".join(text)
