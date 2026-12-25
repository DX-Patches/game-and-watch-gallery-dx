"""Yoshi in Manhole Modern as Gallery 2 and 3 color him: a white belly, cheeks and eyes, a red saddle and red shoes over
his green and black. He is background cells that also hold the platform's sky, earth crumbs and grass, so these colors
would be a fifth in most of his tiles; there they are sprites over his cells (gwg/overlay.py, gwg/src/overlay.asm).

The game draws him with the block drawer (table 5): blocks 0D-0F are the empty platform, 10-22 his poses over it in
cells 7-12 x 5-9 (22 when someone falls, and at GAME OVER), 23-43 Monty Mole, who comes out of one of the four islands
(40-43 put the island back): only his muzzle is sprites."""

import overlay
from vivid import DKJR_TAN, RED, WHITE

SCREENS = []

# his saddle is the white U round a black core on his back: its box (screen pixels) per pose
# (none in the front and back views 18 and 19, nor in the fallen pose 22)
SADDLE = {
    0x10: (75, 58, 78, 61),
    0x11: (75, 57, 78, 61),
    0x12: (71, 60, 74, 63),
    0x13: (71, 58, 74, 61),
    0x14: (71, 59, 74, 62),
    0x15: (81, 58, 86, 62),
    0x16: (81, 59, 86, 63),
    0x17: (78, 59, 83, 64),
    0x1A: (81, 58, 84, 61),
    0x1B: (85, 60, 88, 63),
    0x1C: (85, 58, 88, 61),
    0x1D: (85, 59, 88, 62),
    0x1E: (81, 57, 84, 61),
    0x1F: (73, 58, 78, 62),
    0x20: (73, 59, 78, 63),
    0x21: (76, 59, 81, 64),
}

# a shoe the background design does not find (it looks for a solid 3 x 3 black core): a pixel of
# its inside, the black pixels whose four neighbors are black (the left shoe in the front view)
SHOE_SEEDS = {0x18: (75, 70)}

# paper inside an outline that is open somewhere: the lying Yoshi's tail
OPEN_WHITE = {0x22: [(86, 67), (86, 68), (85, 69), (86, 69), (84, 70), (85, 70), (84, 71)]}

MOLE = 0x23  # his first block

_pristine_sem = {}


def roles(screen, pristine, frame, changed, block):
    """white: the paper his outline encloses in his own cells (the platform's grass strip, which
    his cells keep, stays as the background has it); red: his saddle and the fill of his shoes,
    which the background design reads as their own region (D), or SHOE_SEEDS finds"""
    if block >= MOLE:
        return {q: "muzzle" for q in overlay.enclosed(frame, frame.bgmap(), changed)}
    if id(pristine) not in _pristine_sem:
        _pristine_sem[id(pristine)] = screen.classify(pristine)[0]
    psem = _pristine_sem[id(pristine)]
    pm = pristine.bgmap()
    sem, m = screen.classify(frame)

    grass = lambda x, y: overlay.index_at(pristine, pm, x, y) == 0 and psem[y][x] == "W"
    white = {(x, y) for x, y in overlay.enclosed(frame, m, changed) if not grass(x, y)}
    out = {q: "white" for q in white}

    if block in SADDLE:
        box = lambda g: (
            min(x for x, _ in g), min(y for _, y in g), max(x for x, _ in g), max(y for _, y in g)
        )
        saddle = [g for g in overlay.components(white) if box(g) == SADDLE[block]]
        if len(saddle) != 1:
            raise SystemExit("yoshi_overlay: block %02X has no saddle at %s" % (block, SADDLE[block]))
        out.update((q, "red") for q in saddle[0])

    out.update((q, "white") for q in OPEN_WHITE.get(block, ()))

    for cx, cy in changed:
        for y in range(cy * 8, cy * 8 + 8):
            for x in range(cx * 8, cx * 8 + 8):
                if sem[y][x] == "D" and overlay.index_at(frame, m, x, y) == 3:
                    out[(x, y)] = "red"

    black = lambda x, y: (x // 8, y // 8) in changed and overlay.index_at(frame, m, x, y) == 3
    inside = lambda x, y: all(black(x + a, y + b) for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))
    todo = [SHOE_SEEDS[block]] if block in SHOE_SEEDS else []
    if todo and not inside(*todo[0]):
        raise SystemExit("yoshi_overlay: block %02X: %d,%d is not inside a shoe" % ((block,) + todo[0]))
    while todo:
        x, y = todo.pop()
        if out.get((x, y)) != "red" and inside(x, y):
            out[(x, y)] = "red"
            todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]

    # the light gray beside a shoe's shine, green in the background, is the shoe's red
    shoes = {q for q, role in out.items() if role == "red" and overlay.index_at(frame, m, *q) == 3}
    beside = lambda group, reach: {
        (x + a, y + b) for x, y in group for a in range(-reach, reach + 1) for b in range(-reach, reach + 1)
    }
    gray = {
        (x, y) for cx, cy in changed for y in range(cy * 8, cy * 8 + 8) for x in range(cx * 8, cx * 8 + 8)
        if overlay.index_at(frame, m, x, y) == 1
    }
    for shine in overlay.components(white):
        if len(shine) <= 3 and beside(shine, 2) & shoes:
            for part in overlay.components(gray & beside(shine, 1)):
                if len(part) <= 2:
                    out.update((q, "red") for q in part)

    return out


OVERLAYS = [
    overlay.Overlay(
        state="manhole_m",
        table=5,
        channels=[
            overlay.Channel("yoshi", range(0x0D, 0x23), base=0x0F),
            overlay.Channel("mole", range(MOLE, 0x44)),
        ],
        colors={"yoshi": {"white": WHITE, "red": RED}, "mole": {"muzzle": DKJR_TAN}},
        roles=roles,
        # his pose (05:6490); the mole's island and step (05:7140), which a miss sends ahead (05:679E)
        drawn=overlay.Drawn(pose=0xC261, place=0xC27A, step=0xC27C, lists=(5, 0x7230), places=4, unsure=0x15),
    )
]
