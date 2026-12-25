; Game & Watch Gallery DX - Game Select's star racks. The state's init draws each rack as far open as its game's stars
; go, over cells that otherwise show the wall and the rolled-up rack, so their attributes go by the stars
; (rack_data.inc, made by build.py from gwg/design/menus.py).

INCLUDE "common.inc"
INCLUDE "banks.inc"

DEF wStars EQU $C774            ; per rack (4 left, 4 right): its upper row's stars, then 4 bytes on its lower row's

; after the overlay's code and data, below float data
SECTION "racks", ROMX[$5000], BANK[DX_OVERLAY_BANK]
; RacksLeft, RacksRight: per number of stars 0-5 the routine that writes 3 rows of 7 attributes from hl on, all in
; the same time. RACK_BC, RACK_DE: the attributes it finds in bc and de.
INCLUDE "rack_data.inc"

; \1 = the rack's stars, \2 = its first cell, \3 = its side's routines
MACRO RACK
    ld hl, .next\@
    push hl
    ld a, [\1]
    ld l, a
    ld a, [\1 + 4]
    cp l
    jr nc, .longer\@            ; the longer row, in as many cycles either way
    ld a, l
.longer\@:
    and 7
    add a
    add LOW(\3)
    ld l, a
    ld h, HIGH(\3)
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    push hl
    ld hl, \2
    ret                         ; to the routine, and from there on
.next\@:
ENDM

; From StampState, with the LCD off, in the same time for any stars.
SelectRacks::
    ld a, 1
    ldh [rVBK], a
    ld bc, RACK_BC
    ld de, RACK_DE
FOR I, 4
    RACK wStars + I, $9800 + 32 * (4 + 3 * I) + 1, RacksLeft
    RACK wStars + 8 + I, $9800 + 32 * (4 + 3 * I) + 24, RacksRight
ENDR
    xor a
    ldh [rVBK], a
    ret
