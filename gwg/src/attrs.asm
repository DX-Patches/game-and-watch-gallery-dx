; Game & Watch Gallery DX - background colors that change while a screen runs: the miss marks'
; attributes, and palettes that hold other colors above a scanline than below it. The hooks and
; stubs outside the data banks; the rest is attrs_engine.asm in every data bank.

INCLUDE "common.inc"
INCLUDE "attrs.inc"
INCLUDE "banks.inc"

DEF EngineScan      EQU $4007   ; attrs_engine.asm, in each data bank
DEF EngineMarks     EQU $400A
DEF OverlayFrame    EQU $4001   ; overlay.asm, in DX_OVERLAY_BANK

SECTION "STAT split end", ROM0[$0069]
    jr StatRaster               ; was: pop af / reti, after the pause bar's split at $0061

SECTION "idle hook", ROM0[$023E]
    call IdleHook               ; was: ld a,[wStateChange], in the loop that halts between frames

SECTION "pause exit hook", ROMX[$5FD7], BANK[$0A]
    call PauseExitIE            ; was: ld a,$01 / ldh [rIE],a
    nop

; After the hooks.asm stubs, in reach of the jr at $0069.
SECTION "attr stubs", ROM0[$00AF]

; The game's split has run, in the cycles it always took. While the state's raster runs, its
; routine in WRAM bank 2; ours switch SVBK with interrupts off, so it is 1 whenever a STAT comes.
StatRaster:
    ld a, [wDxRaster]
    and a
    jr z, .done
    ld a, RASTER_WRAM_BANK
    ldh [rSVBK], a
    call wRaster
    ld a, 1
    ldh [rSVBK], a
.done:
    pop af
    reti

; Each time the main loop wakes from its halt. Nested VBlanks return into the logic, never here,
; so the frame's work runs once per frame, after the game's handler, in time the CPU sat halted.
IdleHook:
    ld a, [wStateChange]
    and a
    jr nz, .change
.frame:
    ldh a, [rLY]
    sub LAST_LINE
    cp LINES - LAST_LINE
    jr c, .done                 ; too near the VBlank for any of it
    ld a, [wFrameCount]
    ld hl, wDxFrame
    cp [hl]
    jr z, .done
    ld [hl], a
    ld a, [wDxBank]
    and a
    jr z, .done
    ld hl, EngineScan
    call CallFar
    ld hl, OverlayFrame
    ld a, DX_OVERLAY_BANK
    call CallFar
    ld a, [wDxBank]
    ld hl, EngineMarks
    call CallFar
    jr .frame                   ; a VBlank that came meanwhile left its frame's work to do

.done:
    ld a, [wStateChange]
    ret

.change:
    ; the game's LCD-off wait polls LY every 8 M-cycles: this path adds 16, so it stops the LCD on the same cycle as the
    ; original
    nop
    nop
    ret

ASSERT @ <= $0100, "attr stubs overflow into the cartridge header"

SECTION "pause exit", ROMX[$7FF2], BANK[$0A]
; The pause bar has slid away: VBlank on, and STAT too while the state's raster runs.
PauseExitIE:
    ld a, [wDxRaster]
    and a
    ld a, 1
    jr z, .set
    ld a, 3
.set:
    ldh [rIE], a
    ret
