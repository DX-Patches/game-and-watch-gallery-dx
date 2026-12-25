; Game & Watch Gallery DX - patches to the original code, and the bank 0 stubs they call.

INCLUDE "common.inc"
INCLUDE "banks.inc"             ; generated: DX_LAST_BANK
INCLUDE "attrs.inc"

SECTION "header CGB flag", ROM0[$0143]
    db $C0                      ; Game Boy Color only

SECTION "header ROM size", ROM0[$0148]
    db $04                      ; 512 KB

SECTION "entry hook", ROM0[$0101]
    jp Boot                     ; was: jp Start

SECTION "screen load hook", ROM0[$021D]
    call LoadScreen             ; was: call CallFar (the loader for the state's tiles and map)

SECTION "state init hook", ROM0[$0225]
    call InitState              ; was: call $0247 (the state's own init)


; $006B-$00FF held padding in the original ROM.
SECTION "bank 0 stubs", ROM0[$006B]

; Only the cartridge entry gets here, with A = $11 on a Game Boy Color. The soft reset
; (A+B+Start+Select) starts at $0196 and would see leftover registers.
Boot:
    cp $11
    jp z, Start
    ld a, BANK(Lockout)
    ld [rROMB], a
    jp Lockout

; Runs with the LCD off and interrupts disabled, after the game has loaded the state's
; graphics. Asks each data bank in turn to color the state; the one that has it sets wDxBank.
LoadScreen:
    call CallFar
    xor a
    ld [wDxBank], a
    ld hl, EngineApplyState
    jp RunEngine

; The state's own init, with the LCD off; stamps go in last because the init can redraw map
; cells (the title redraws its text line).
InitState:
    call StateInit
    ld hl, EngineStampState
    jp RunEngine

; hl = entry point of the engine in a data bank. Calls it in each bank until one has the state.
RunEngine:
    ld a, [$4000]
    push af
    ld a, DX_FIRST_BANK
.try:
    ld [rROMB], a
    push hl
    call .enter
    pop hl
    jr nc, .done
    ld a, [$4000]
    inc a
    cp DX_LAST_BANK + 1
    jr c, .try
.done:
    pop af
    ld [rROMB], a
    ret
.enter:
    jp hl

ASSERT @ <= $0100, "bank 0 stubs overflow into the cartridge header"


; Banks past the original's 16 are padding this patch added, and the color data ends at
; DX_LAST_BANK, so the first bank after it is empty and nothing ever selects it.
SECTION "lockout", ROMX[$4000], BANK[DX_LAST_BANK + 1]

INCLUDE "lockout.inc"
