; Shown instead of the game on anything that is not a Game Boy Color: a still screen with a few
; lines of text. Boot jumps here before the game has set anything up.
; The text comes from lockout_data.inc, which tools/dx/lockout.py writes: LockoutTiles (one bit
; per pixel), LockoutMap (LOCKOUT_ROWS rows of 20 tile numbers) and LOCKOUT_TOP.

DEF LOCKOUT_LCDC EQU $FF40
DEF LOCKOUT_SCY  EQU $FF42
DEF LOCKOUT_SCX  EQU $FF43
DEF LOCKOUT_LY   EQU $FF44
DEF LOCKOUT_BGP  EQU $FF47
DEF LOCKOUT_NR52 EQU $FF26
DEF LOCKOUT_IE   EQU $FFFF

Lockout:
    di
    xor a
    ldh [LOCKOUT_IE], a         ; so nothing wakes the halt at the end
    ldh [LOCKOUT_NR52], a       ; sound off
.waitVBlank:                    ; the LCD may only be turned off during VBlank
    ldh a, [LOCKOUT_LY]
    cp 145
    jr nz, .waitVBlank
    xor a
    ldh [LOCKOUT_LCDC], a
    ldh [LOCKOUT_SCY], a
    ldh [LOCKOUT_SCX], a

    ; tile 0 is the blank one, and the whole tilemap starts out as it
    ld hl, $8000
    ld b, 16
.blank:
    ld [hl+], a
    dec b
    jr nz, .blank
    ld hl, $9800
    ld bc, 32 * 32
.clear:
    xor a
    ld [hl+], a
    dec bc
    ld a, b
    or c
    jr nz, .clear

    ; the ROM holds one bit per pixel, so each byte goes to both bit planes: black on white
    ld hl, LockoutTiles
    ld de, $8010
    ld bc, LOCKOUT_TILES * 8
.tile:
    ld a, [hl+]
    ld [de], a
    inc de
    ld [de], a
    inc de
    dec bc
    ld a, b
    or c
    jr nz, .tile

    ld hl, LockoutMap
    ld de, $9800 + LOCKOUT_TOP * 32
    ld b, LOCKOUT_ROWS
.row:
    ld c, 20
.cell:
    ld a, [hl+]
    ld [de], a
    inc de
    dec c
    jr nz, .cell
    ld a, e                     ; on to the next row of the 32-wide map
    add 32 - 20
    ld e, a
    jr nc, .sameHigh
    inc d
.sameHigh:
    dec b
    jr nz, .row

    ld a, %11100100             ; the plain four shades
    ldh [LOCKOUT_BGP], a
    ld a, %10010001             ; LCD on, tiles at $8000, map at $9800, background on
    ldh [LOCKOUT_LCDC], a
.stop:
    halt
    nop
    jr .stop

INCLUDE "lockout_data.inc"
