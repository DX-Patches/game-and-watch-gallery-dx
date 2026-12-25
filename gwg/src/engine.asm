; Game & Watch Gallery DX - color engine.
; Assembled once per data bank (-D DX_BANK=n), so the engine never has to switch banks to
; reach the screen data stored after it.

INCLUDE "common.inc"

DEF RECORD_PAD EQU 14           ; in a state's record (build.py): dw n, db r for LoadPad

SECTION "dx engine {DX_BANK}", ROMX[$4000], BANK[DX_BANK]

    db DX_BANK
    jp ApplyState               ; $4001
    jp StampState               ; $4004
    jp EngineScan               ; $4007 (attrs_engine.asm)
    jp EngineMarks              ; $400A

; Out: hl = the state's record, or carry set if the state is not in this bank.
FindState:
    ld a, [wState]
    cp 64
    ccf
    ret c
    add a
    or LOW(StateIndex)
    ld l, a
    ld h, HIGH(StateIndex)
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    scf
    ret z
    and a
    ret

; Called with the LCD off while a state loads, after the game's own load. Colors the state if this
; bank has its data. Out: carry set if the state is not in this bank.
ApplyState:
    call FindState

    ; hl = state record: palettes, tiles, attributes, window attributes, stamps
    ret c
    call MarkSetup              ; attrs_engine.asm
    push hl
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld a, $80
    ldh [rBCPS], a
    ld c, LOW(rBCPD)
    call Write64
    ld a, $80
    ldh [rOCPS], a
    ld c, LOW(rOCPD)
    call Write64
    pop hl
    inc hl
    inc hl
    ld a, [hl+]
    ld c, a
    ld a, [hl+]
    ld b, a
    push hl
    or c
    jr z, .attributes
    ld h, b
    ld l, c

    ; 1: other cells may show tiles through bank 1, so copy them all first
    ld a, [hl+]
    and a
    jr z, .overlay
    push hl
    call LoadTilesBank1
    pop hl
.overlay:
    ld a, 1
    ldh [rVBK], a

.run:                           ; runs of up to 255 tiles, then a 0
    ld a, [hl+]
    and a
    jr z, .attributes
    ld b, a
.tile:
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a

    ; 16 bytes unrolled, 5 M-cycles a byte where a counted loop takes 10: a tile starts on a multiple of 16, so its low
    ; address byte never carries. The title's re-indexed tiles need that time to fit in its padded load.
REPT 15
    ld a, [hl+]
    ld [de], a
    inc e
ENDR
    ld a, [hl+]
    ld [de], a
    dec b
    jr nz, .tile
    jr .run

.attributes:
    ld a, 1
    ldh [rVBK], a
    pop hl
    ld a, [hl+]
    ld c, a
    ld a, [hl+]
    ld b, a
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    push hl
    ld d, b
    ld e, c
    ld hl, $9800
    call Rle
    pop hl
    ld a, h
    or l
    jr z, .done
    ld d, h
    ld e, l
    ld hl, $9C00
    call Rle
.done:
    xor a
    ldh [rVBK], a
    ret                         ; carry is clear

; Called with the LCD off after the state's own init, which may redraw map cells. Puts the tile
; numbers of the state's stamps into the background map. Out: carry set if the state is not in
; this bank.
StampState:
    call FindState
    ret c
    ld a, [wState]
    cp RACK_STATE
    call z, Racks
    call StateExtras            ; attrs_engine.asm
    push hl
    ld de, 8
    add hl, de
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    jr z, .pad                  ; no stamps
    ld a, [hl+]
    ld b, a

.stamp:
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [hl+]
    ld [de], a
    dec b
    jr nz, .stamp
.pad:
    ; pads the state's load to a fixed length, to the cycle (load_pad.json, tools/load_pad.py), so a change to a screen
    ; doesn't shift the frames after it
    pop hl
    ld de, RECORD_PAD
    add hl, de
    ld a, [hl+]
    ld c, a
    ld a, [hl+]
    ld b, a
    ld e, [hl]
    call LoadPad
    and a
    ret

; Game Select's racks (racks.asm). Keeps hl.
Racks:
    push hl
    ld hl, SelectRacks
    ld a, DX_OVERLAY_BANK
    call CallFar
    pop hl
    ret

; bc = n >= 1, e = r (0-6): 7 * (n - 1) + r M-cycles more than n = 1, r = 0 takes.
LoadPad:
    ld a, 6
    sub e
    ld hl, .nops
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    jp hl

.nops:
REPT 6
    nop
ENDR
.loop:
    dec bc
    ld a, b
    or c
    jr nz, .loop
    ret

; Runs the game's own tile loader once more with VRAM bank 1 selected: a full second copy of
; the state's tiles, which the re-indexed ones are then written over.
LoadTilesBank1:
    ld a, 1
    ldh [rVBK], a
    ld hl, LoadTileSets
    ld a, BANK_LOADER
    call CallFar
    xor a
    ldh [rVBK], a
    ret

; Writes 64 bytes from hl to the palette data port in c.
Write64:
    ld b, 8
.loop:
REPT 8
    ld a, [hl+]
    ldh [c], a
ENDR
    dec b
    jr nz, .loop
    ret

; Expands the game's tilemap RLE (n, value = run; $80|n and n bytes = literal; 0 = end) from
; de to hl. Runs go in eight bytes a turn, which leaves the load time LoadPad gives back.
Rle:
    ld a, [de]
    inc de
    and a
    ret z
    bit 7, a
    jr nz, .literal
    ld b, a
    ld a, [de]
    inc de
    srl b
    jr nc, .pairs
    ld [hl+], a
.pairs:
    srl b
    jr nc, .fours
    ld [hl+], a
    ld [hl+], a
.fours:
    srl b
    jr nc, .eights
REPT 4
    ld [hl+], a
ENDR
.eights:
    inc b
    dec b
    jr z, Rle

.run:
REPT 8
    ld [hl+], a
ENDR
    dec b
    jr nz, .run
    jr Rle

.literal:
    and $7F
    ld b, a
.copy:
    ld a, [de]
    inc de
    ld [hl+], a
    dec b
    jr nz, .copy
    jr Rle

INCLUDE "attrs_engine.asm"
INCLUDE "overlay_match.inc"     ; generated (overlay.py): the overlay's blocks as the queue holds them
INCLUDE "data.inc"
IF DX_BANK == HEADS_BANK
INCLUDE "heads.asm"
ENDC
