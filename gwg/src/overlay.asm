; Game & Watch Gallery DX - sprites over a figure the game draws as background blocks (Yoshi in
; Manhole Modern), for the colors its cells cannot hold. gwg/overlay.py makes the data; the idle
; hook (attrs.asm) calls in once a frame, after the data bank's engine has read the queue.

INCLUDE "common.inc"
INCLUDE "attrs.inc"
INCLUDE "banks.inc"
INCLUDE "overlay_gen.inc"

DEF EMIT_LATE  EQU 141          ; the eight sprites at most take three lines, before the VBlank
DEF ICON_LATE  EQU 141          ; a row takes two lines at most, before the VBlank
DEF ICON_TILE  EQU $8EF0        ; tile EF
DEF REUSE_LATE EQU 135          ; a look through the whole OAM takes six
DEF FIGURE_WAIT EQU 60          ; no figure's sprites take a load longer than this many turns

SECTION "overlay", ROMX[$4000], BANK[DX_OVERLAY_BANK]
    db DX_OVERLAY_BANK
    jp FrameOverlay             ; OverlayFrame
    jp FloatFrame               ; $4004 (float.asm)

; From the idle hook, once a frame: in the overlay's state its sprites after the game's (EngineScan has found the blocks
; the queue draws). In the other states the companions, the cell sprites and the floating palettes come before the rest
; of the idle work, as a frame without them shows holes in a face or a dress in another color.
FrameOverlay:
    ld a, [wState]
    cp OVL_STATE
    jr nz, .others
    ld a, [wStateChange]
    and a
    ret nz
    ldh a, [rLY]
    cp EMIT_LATE
    jr c, .in_time
    cp LINES
    ret c                       ; this frame shows none
.in_time:
    ld a, [wFrameCount]
    ld hl, wDxFrame
    cp [hl]
    ret nz                      ; a VBlank came meanwhile: the idle hook does the new frame's work
    ldh a, [hOamNext]
    ld e, a
    ld d, HIGH(wShadowOam)
    ld a, [wOverlayBlock]
    call Block
    ld a, [wOverlayBlock + 1]
    call Block
    jr Icon

.others:
    call Companions             ; companion.asm
    jp FloatSprites

; Manhole's corner icon: the game draws one of three looks in bank 0's tile, whose colors 0 and 2 would need a palette
; of their own. Its cell shows a copy in bank 1: 0 as 2 (Yoshi's white), 2 as 1 (his green). A row a frame, all of them
; after a load.
Icon:
    ld hl, wIconRows
    ld a, [hl]
    and a
    ld c, a
    ld a, [wFrameCount]
    jr nz, .rows
    inc c
.rows:
    ld [hl], 0
    ld b, a

.row:
    ld a, b
    and 7
    add a
    add LOW(ICON_TILE)
    ld l, a
    ld h, HIGH(ICON_TILE)
    ldh a, [rLY]
    cp LINES
    jr nc, .in_time
    cp ICON_LATE
    ret nc
.in_time:
    ld a, 2
    call StatClearFor           ; float.asm
    push bc
    di
    WAIT_HBLANK
    ld a, [hl+]
    ld d, a
    ld e, [hl]
    or e
    ld b, a
    ld a, 1
    ldh [rVBK], a
    ld a, d
    xor e
    cpl
    ld [hl-], a
    ld [hl], b
    xor a
    ldh [rVBK], a
    ei
    pop bc
    inc b
    dec c
    jr nz, .row
    ret

; From StateExtras, with the LCD off: a game picked up from its Interrupt Save starts with its first figure in the map
; already, a frame before the idle hook's first sprites, which go into the shadow OAM here for the first VBlank to send.
; The second figure's cells only come with its next step.
FirstFigure::
    ld a, [wState]
    cp OVL_STATE
    ret nz
    ldh a, [hScrollY]
    and a
    jr z, .fresh
    ld a, [OVL_STEP]
    ld [wGoneStep], a
    ld a, [OVL_POSE]
    ld de, wShadowOam
    jr Block

.fresh:
    ld [wGoneStep], a
    ld a, FIGURE_WAIT
.wait:
    dec a
    jr nz, .wait
    ret

; a = a block, de -> the shadow OAM: its sprites. Out: de past them.
Block:
    sub OVL_FIRST
    cp OVL_COUNT
    ret nc                      ; none
    add a
    ld hl, OverlayBlocks
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    ret z
    ld a, [hl+]
    ld b, a
    ; fall through

; Copies b entries {y, x, tile, attributes} from hl to the shadow OAM at de. When they don't all fit, the rest take the
; places of game entries that are off the screen to the side, as many as there are. Out: de past them.
Emit:
    ld a, OAM_END
    sub e
    rrca
    rrca
    cp b
    jr c, .crowded

.entry:
REPT 4
    ld a, [hl+]
    ld [de], a
    inc e
ENDR
    dec b
    jr nz, .entry
    ret

.crowded:
    ld c, a
    ld a, b
    sub c
    ld b, c
    ld c, a                     ; those that don't fit
    inc b
    dec b
    call nz, .entry
    ld b, c
    call .hidden
    ld e, OAM_END
    ret

.hidden:
    ldh a, [rLY]
    cp LINES
    jr nc, .in_time
    cp REUSE_LATE
    ret nc
.in_time:
    ldh a, [hOamNext]
    sub 3                       ; the game's last entry's X
    ret c
    ld e, a

.look:
    ld a, [de]
    dec a
    cp 167
    jr c, .seen
    dec e
REPT 4
    ld a, [hl+]
    ld [de], a
    inc e
ENDR
    dec b
    ret z
    ld a, e
    sub 7
    ld e, a
    jr nc, .look
    ret

.seen:
    ld a, e
    sub 4
    ld e, a
    jr nc, .look
    ret

INCLUDE "overlay_data.inc"
