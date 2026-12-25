; Definitions shared by attrs.asm (bank 0) and attrs_engine.asm (the data banks).

DEF rLCDC            EQU $FF40
DEF rSTAT            EQU $FF41
DEF rLY              EQU $FF44
DEF rLYC             EQU $FF45
DEF rSVBK            EQU $FF70
DEF rIF              EQU $FF0F
DEF rIE              EQU $FFFF
DEF rHDMA1           EQU $FF51
DEF rHDMA2           EQU $FF52
DEF rHDMA3           EQU $FF53
DEF rHDMA4           EQU $FF54
DEF rHDMA5           EQU $FF55

; --- the original game ---
DEF wPauseLine       EQU $C0A1  ; the LYC the VBlank handler sets: the pause bar's height, else 0
DEF hScrollY         EQU $FF91  ; SCY's shadow: $90 while the pause bar is out
DEF wQueue           EQU $C800  ; the map writes the logic queued for the next VBlank: entries
                                ; [hi, lo, mode << 6 | count, bytes], 0 ends; 00:065D puts a
                                ; block in as one mode-0 entry per row
DEF wFrameCount      EQU $C0A8  ; counted by the VBlank handler before the logic
DEF hOamNext         EQU $FF99  ; offset of the next free entry in the shadow OAM
DEF wShadowOam       EQU $C000
DEF OAM_END          EQU 40 * 4

; --- ours: the top of WRAM, which the game never touches (its stack starts at $DFEF) ---
DEF wDxFlags         EQU $DFF0  ; the work the idle hook still owes the state:
DEF DX_HEAL          EQU 0      ;   every mark cell's attribute redone from the map
DEF DX_SETUP         EQU 1      ;   the setup a load leaves to the first idle frames (MarkReady)
DEF DX_OVL_START     EQU 2      ;   the overlay's blocks reset (EngineScan)
DEF DX_FLOAT_IN      EQU 3      ; an OBJ slot holds the state's floating palette (float.asm)
DEF DX_MARKS         EQU 4      ; this frame's queue writes mark cells (EngineScan, EngineMarks)
DEF DX_FLOAT_START   EQU 5      ; every OBJ slot holds its own colors again (float.asm)
DEF DX_MISSES        EQU %11000000 ; the count of misses whose heads the marks show (float.asm MissChange)
DEF DX_LOADED        EQU %100111 ; what a load leaves to do
DEF wDxFrame         EQU $DFF1  ; wFrameCount when the idle hook last did the frame's work
DEF wDxRect          EQU $DFF2  ; 4 bytes: the mark cells' first and last column, first and last row
DEF wDxHealNext      EQU $DFF6  ; the next cell DX_HEAL redoes
DEF wDxRaster        EQU $DFF7  ; 0: no raster; bit 7: all the time; bit 6: with the pause bar;
                                ; bits 0-5: the mark positions showing a head that borrows a slot
DEF wDxBank          EQU $DFF8  ; the data bank holding the state's record, 0 for none
DEF wDxMarks         EQU $DFF9  ; 2 bytes: the state's mark table in wDxBank, 0 if none
DEF wOverlayBlock    EQU $DFFB  ; per channel, the last block the queue drew, $FF none (2 bytes)
DEF wIconRows        EQU $DFFD  ; the corner icon's rows to copy in the next frame, 0: one (overlay.asm)
DEF wGoneStep        EQU $DFFE  ; in a game picked up from its Interrupt Save, the step of a second figure that its map
                                ; lacks until the next step, 0 for none (overlay.asm)
; companion.asm's, in states without an overlay:
DEF wMore            EQU $DFFB  ; 2 bytes: the head of the companions that go last, high byte 0 for none
DEF wHole            EQU $DFFD  ; the shadow OAM offset of the first tile whose entry it cleared, 0 for none; then:
DEF CELLS_IN         EQU 1      ;   it has placed the state's cell sprites (float.asm), and
DEF PALETTES_IN      EQU 2      ;   given the marked entries last frame's palettes
DEF wMoreAnchor      EQU $DFFE  ; the shadow OAM offset of their figure's anchor, or of the last figure's but the
                                ; LAST ones
DEF wLastAnchor      EQU $DFFF  ; and of the first anchor the last scan found, 0 for none

; WRAM bank 2, which a Game Boy game never sees: the raster routine and its data, copied there
; for each state that has one.
DEF wRaster          EQU $D000
DEF RASTER_WRAM_BANK EQU 2

DEF wShadow          EQU $D000  ; in WRAM bank 3: per map cell, the tile its attribute was last set for
DEF SHADOW_WRAM_BANK EQU 3
DEF FLOAT_WRAM_BANK  EQU 4      ; float.asm's, and:
DEF wHolds           EQU $D000  ;   per OBJ slot, the fallback + 1 of the floating palette it holds
DEF FLOAT_MARK       EQU 4      ;   OAM attribute bit: the entry's palette floats

DEF LINES            EQU 144
DEF HEADS            EQU $9800 + 32 + 14 ; Fire's miss marks in the map: three heads of 2 x 2 cells side by side
DEF HEAD_COLUMNS     EQU 6
DEF LAST_LINE        EQU 139    ; the idle hook's steps end by about this line: the CPU halts at VBlank as before
DEF RASTER_ALWAYS    EQU $80    ; the raster's kinds (attrs.py)
DEF RASTER_PAUSE     EQU $40

; With interrupts off: to the start of an HBlank (VRAM and palettes open for it and the next
; line's mode 2), or on at once in VBlank.
MACRO WAIT_HBLANK
.drawing\@:
    ldh a, [rSTAT]
    and 3
    cp 1
    jr z, .open\@
    cp 3
    jr nz, .drawing\@
.hblank\@:
    ldh a, [rSTAT]
    and 3
    jr nz, .hblank\@
.open\@:
ENDM
