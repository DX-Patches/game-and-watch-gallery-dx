; Background colors that change while a screen runs, the data bank part (see attrs.asm). Included
; by engine.asm, so every data bank has its own copy.

INCLUDE "attrs.inc"
INCLUDE "banks.inc"             ; generated: DX_OVERLAY_BANK (FloatFrame)

DEF RECORD_MARKS  EQU 10       ; offsets in a state's record (data.inc)
DEF RECORD_RASTER EQU 12
DEF MARKS_SPRITES EQU 4        ; in a mark table: dw tiles, raster info, sprites; db first and last
DEF MARKS_RECT    EQU 6        ;   column, first and last row, width; dw a cell entry per cell, row
DEF MARKS_WIDTH   EQU 10       ;   by row
DEF MARKS_CELLS   EQU 11
DEF INFO_SIZE     EQU 7        ; in a raster info: db line A-1, line B-1, kind; dw top, scene;
                               ;   db size; the block for WRAM bank 2
DEF MARK_WRITE    EQU 0        ; flag bits of a cell's tile (attrs.py MARK_WRITE, MARK_BORROWS)
DEF MARK_BORROWS  EQU 1
DEF GROUP_MASK    EQU $3F      ; a page table's byte: the group + 1, and the channels of its blocks
DEF GROUP_FIRST   EQU 6
DEF GROUP_SECOND  EQU 7
DEF MAX_NOTED     EQU 6        ; queue entries EngineScan keeps on the stack to match
DEF FloatFrameAt  EQU $4004    ; float.asm, in DX_OVERLAY_BANK
DEF MARK_LATE     EQU 141      ; from this line on, no time for a sprite over a head: it takes two and a half

; Called with the LCD off while a state loads, before its own init. Only what the next frames need before the idle
; hook's first run: the load has to fit in its fixed length (load_pad.json), or the frames after it would start later.
; hl = the state's record, kept.
MarkSetup:
    ld a, DX_BANK
    ld [wDxBank], a
    xor a
    ld [wDxRaster], a
    ld [wDxHealNext], a         ; MarkReady's step, which a half-done heal could leave
    ld a, DX_LOADED
    ld [wDxFlags], a
    ret

; Called with the LCD off and interrupts disabled after the state's own init, which has set IE.
; A raster that runs all the time starts here, for the first frame; the rest waits for MarkReady.
; hl = the record, kept.
StateExtras:
    push hl
    ld de, RECORD_RASTER
    add hl, de
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    jr z, .done
    inc hl
    inc hl
    bit 7, [hl]
    dec hl
    dec hl
    jr z, .figure
    push hl
    ld de, INFO_SIZE
    add hl, de
    ld c, [hl]
    inc hl
    ld de, wRaster

    ; with WRAM bank 2 mapped the stack's pushes land there too, and come back from there
    ld a, RASTER_WRAM_BANK
    ldh [rSVBK], a
    call CopyBytes
    ld a, 1
    ldh [rSVBK], a
    ld a, RASTER_ALWAYS
    ld [wDxRaster], a
    pop hl
    call RasterSwitch

.done:
    pop hl
    ret

.figure:
    ld hl, FirstFigure          ; overlay.asm
    ld a, DX_OVERLAY_BANK
    call CallFar
    jr .done

; c bytes from hl to de
CopyBytes:
    ld a, [hl+]
    ld [de], a
    inc de
    dec c
    jr nz, CopyBytes
    ret

; From the idle hook, first of the frame's work, in the overlay's state: the last block each channel draws in the queue
; the next VBlank flushes. In play the game's own bytes name both, as the walk takes nine lines or more on the very
; frames that also need a new pose's tiles; while paused they run ahead. Out: carry if this frame's lines ran out.
EngineScan:
    ld a, [wStateChange]
    and a
    ret nz
    ld a, [wState]
    cp MATCH_STATE
    ret nz
    ld hl, wDxFlags
    bit DX_OVL_START, [hl]
    jr z, .queue
    res DX_OVL_START, [hl]

    ; the state's first frame: the map shows its first figure, the first channel's first block
    ld hl, wOverlayBlock
    ld a, MATCH_FIRST
    ld [hl+], a
    ld a, $FF
    ld [hl+], a
    ld [hl], 8                  ; wIconRows
.queue:
    ldh a, [hScrollY]
    and a
    jr nz, .walk
    ld a, [MATCH_POSE]
    sub MATCH_FIRST
    cp MATCH_COUNT
    jr nc, .walk                ; no pose there (between games)
    add MATCH_FIRST
    ld [wOverlayBlock], a       ; before the walk, whose lines may run out
    ld a, [MATCH_STEP]          ; the second figure's next step, 0 while it is away
    and a
    jr z, .pose
    cp MATCH_STEP_UNSURE
    jr z, .walk                 ; the game may have skipped to it: the step it drew is not the one before
    ld hl, wGoneStep
    cp [hl]
    jr z, .pose                 ; not in the map yet
    ld [hl], 0
    ld c, a
    ld a, [MATCH_PLACE]
    swap a
    add a                       ; MATCH_STEPS bytes a place
    add c
    add LOW(MatchSteps - 1)
    ld l, a
    adc HIGH(MatchSteps - 1)
    sub l
    ld h, a
    ld a, [hl]
    ld [wOverlayBlock + 1], a

.pose:
    and a
    ret

.walk:
    ; the walk notes the entries at a group's first-row address (a copy across, in page $98 or $99) on the stack; then
    ; they are matched from the last back, as a block drawn later in the frame covers one drawn before it
    ld hl, wQueue
    ld b, 0                     ; entries noted
.entry:
    ldh a, [rLY]
    cp LAST_LINE
    jr nc, .late

.go:
    ld a, [hl+]
    sub HIGH($9800)
    jr c, .low                  ; the end, or tiles
    cp 2
    jr nc, .past
    add HIGH(MatchLo98)
    ld d, a
    ld e, [hl]
    ld a, [de]
    and a
    jr z, .past
    ld a, b
    cp MAX_NOTED
    jr nc, .late_drop
    dec hl
    push hl
    inc hl
    inc b

.past:
    inc hl
    ld a, [hl+]
    cp $40
    jr nc, .other
    and a
    jr z, .page
.skip:
    add l
    ld l, a
    jr nc, .entry
    inc h
    jr .entry

.other:
    cp $C0
    jr nc, .fill
    and $3F
    jr nz, .skip
.page:
    inc h                       ; a count of 0 is 256
    jr .entry
.fill:
    inc hl
    jr .entry
.late:
    cp LINES
    jr nc, .go                  ; in the VBlank lines a whole frame is still ahead

.late_drop:
    inc b
    jr .drop
.dropping:
    pop hl
.drop:
    dec b
    jr nz, .dropping
    scf
    ret

.low:
    add HIGH($9800)
    jr nz, .past
    ld c, 0                     ; the channels given their block
.noted:
    inc b
    dec b
    jr z, .done
    pop hl
    dec b
    ld a, c
    cp 3
    jr z, .noted                ; both channels have theirs: the rest are drawn over
    ldh a, [rLY]
    cp LAST_LINE - 2            ; a match takes up to two lines
    jr c, .match
    cp LINES
    jr c, .late_drop
.match:
    ld a, [hl+]
    add HIGH(MatchLo98) - HIGH($9800)
    ld d, a
    ld e, [hl]
    ld a, [de]
    bit GROUP_FIRST, a
    jr z, .any
    bit 0, c
    jr nz, .noted               ; only the first channel's start there, and that channel has its own
.any:
    bit GROUP_SECOND, a
    jr z, .find
    bit 1, c
    jr nz, .noted
.find:
    dec hl
    ld d, h
    ld e, l
    push bc
    call FindBlock
    pop bc
    jr nz, .noted
    ld hl, wOverlayBlock
    ld e, 1
    cp MATCH_SPLIT
    jr c, .channel
    inc hl
    inc e
.channel:
    ld d, a
    ld a, c
    and e
    jr nz, .noted               ; drawn over later in the frame
    ld a, c
    or e
    ld c, a
    ld [hl], d
    jr .noted

.done:
    and a
    ret

; hl -> a queue entry. Out: hl -> the next one (a fill has one byte, a count of 0 is 256).
NextEntry:
    inc hl
    inc hl
    ld a, [hl+]
    cp $C0
    jr nc, .fill
    and $3F
    jr z, .page
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ret

.page:
    inc h
    ret
.fill:
    inc hl
    ret

; a = a block group's number + 1, de -> a mode-0 queue entry at the group's first-row address.
; Out: z if one of the group's blocks starts there: a = the block. Keeps de.
FindBlock:
    and GROUP_MASK
    dec a
    add a
    ld hl, MatchGroups
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    inc de
    inc de
    ld a, [de]
    dec de
    dec de
    ld c, a                     ; the entry's count: the block's width
    ld a, [hl+]
    ld b, a                     ; widths

.width:
    ld a, [hl+]
    cp c
    ld a, [hl+]                 ; the bytes after this
    jr z, .this
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    dec b
    jr nz, .width
    or 1
    ret

.this:
    ld a, [hl+]
    ld b, a                     ; the queue bytes whose sum tells them apart
    ld c, 0
    and a
    jr z, .summed               ; one block of this width: no bytes
.sum:
    ld a, [hl+]
    push hl
    add e
    ld l, a
    ld a, d
    adc 0
    ld h, a
    ld a, [hl]
    pop hl
    add c
    ld c, a
    dec b
    jr nz, .sum
.summed:
    ld b, c
    ld a, [hl+]

.block:
    push af
    ld a, [hl+]
    cp b
    jr nz, .next
    ld a, [hl+]                 ; its last row's count, 0 for one row
    and a
    jr z, .found
    push hl
    add e
    ld l, a
    ld a, d
    adc 0
    ld h, a
    inc de
    inc de
    ld a, [de]                  ; the first row's count
    dec de
    dec de
    cp [hl]
    pop hl
    jr z, .found
    dec hl
.next:
    inc hl
    inc hl
    pop af
    dec a
    jr nz, .block
    or 1
    ret

.found:
    pop af
    ld a, [hl]
    cp a
    ret

; Paused: the game queues the base and the pose drawn over it every frame, and as the flush runs
; past VBlank it can drop the pose's last rows. The pose's tiles go into the base's rows too, so
; whatever lands shows the pose whole; the entries it has no time for stay as they are.
Rewrite:
    ld a, [wOverlayBlock]
    sub MATCH_FIRST
    cp MATCH_COUNT
    jr nc, .no
    add a
    ld hl, MatchByBlock
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    jr z, .no                   ; not drawn inside the base

    ; the base's entries in the queue: at its first row's address, as wide as it
    push hl
    ld hl, wQueue
.entry:
    ldh a, [rLY]
    cp LAST_LINE
    jr c, .in_time
    cp LINES
    jr c, .end
.in_time:
    ld a, [hl]
    and a
    jr z, .end
    cp MATCH_BASE_HI
    jr nz, .next
    inc hl
    ld a, [hl+]
    cp MATCH_BASE_LO
    jr nz, .back
    ld a, [hl]
    cp MATCH_BASE_W
.back:
    dec hl
    dec hl
    jr nz, .next
    ld d, h
    ld e, l
    pop hl
    push hl
    push de
    call Overwrite
    pop hl

.next:
    call NextEntry
    jr .entry
.end:
    pop hl
.no:
    and a
    ret

; hl -> the pose's record {db w, h, offset into the base's rows; tiles}, de -> the base's first
; queue entry: the pose's rows into the base's, MATCH_STRIDE bytes apart.
Overwrite:
    ld a, [hl+]
    ld c, a
    ld a, [hl+]
    ld b, a
    ld a, [hl+]
    add 3
    add e
    ld e, a
    adc d
    sub e
    ld d, a

.row:
    push bc
    push de
.byte:
    ld a, [hl+]
    ld [de], a
    inc de
    dec c
    jr nz, .byte
    pop de
    ld a, e
    add MATCH_STRIDE
    ld e, a
    adc d
    sub e
    ld d, a
    pop bc
    dec b
    jr nz, .row
    ret

; From the idle hook, last of the frame's work.
EngineMarks:
    call .work

    ; a VBlank between here and the main loop's halt would run the next frame's logic, and the halt then sleep through
    ; that frame's idle time: so work that ends in the last line waits for it here
    ldh a, [rLY]
    cp LINES - 1
    ret nz
    ld a, [wStateChange]
    and a
    ret nz                      ; the main loop goes on to the load without a halt

    ; no polling: the game's tile writes in the VBlank have only a few cycles to spare after a halt's prompt interrupt
    ldh a, [rSTAT]
    and 3
    ld a, [wDxFrame]
    ld hl, wFrameCount
    jr z, .hblank
    cp [hl]
    ret nz                      ; it came meanwhile
    halt                        ; the line's HBlank is still ahead, so it cannot have
    nop
    ret

.hblank:
REPT 52
    nop
ENDR
    ret

.work:
    ldh a, [rLY]
    cp LINES
    jr nc, .ahead
    cp LINES - 2
    ret nc                      ; too near the VBlank to start: FloatFrame has every mark cell redone for the queue
                                ; that went unread
.ahead:
    ld a, [wFrameCount]         ; after the line, as a VBlank between the two would pass both
    ld hl, wDxFrame
    cp [hl]
    ret nz                      ; one came meanwhile: the idle hook does the new frame's work, and the same
    call MarkWork
    call MarkSprites
    ld hl, FloatFrameAt
    ld a, DX_OVERLAY_BANK
    jp CallFar

; Sprites over the heads for colors their palettes lack, after the game's own sprites (its
; handler clears the OAM's tail each frame). None while paused: the pause bar covers the marks.
MarkSprites:
    ld a, [wStateChange]
    and a
    ret nz
    ld a, [wDxFlags]
    and 1 << DX_SETUP
    ret nz                      ; their tiles are not in yet
    ld a, [wDxRaster]
    and $3F
    ld c, a                     ; the positions showing a head that borrows a slot
    ldh a, [hScrollY]
    and a
    ret nz
    ld hl, wDxMarks
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    ret z
    ld de, MARKS_SPRITES
    add hl, de
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    ret z
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [de]
    and a
    ret z                       ; no misses: no head shows

    ; StatClear, but quick where the next STAT comes after the VBlank
    ldh a, [rLY]
    ld b, a
    ldh a, [rLYC]
    cp b
    call nc, StatClear
    ld a, [hl+]
    ld b, a
    ld de, wShadowOam + OAM_END - 4 ; from the last entry down: the companions end below it, wherever that is

.entry:
    ld a, [hl+]                 ; its position's bit, 0 for a head in a slot of its own
    and a
    jr z, .any
    and c
    jr z, .skip
.any:
    ldh a, [rLY]
    sub MARK_LATE
    cp LINES - MARK_LATE
    ret c
    ld a, [de]
    and a
    ret nz                      ; the OAM is full
    push bc
    ld a, [hl+]
    ld c, a
    ld a, [hl+]
    ld b, a
    di
    ld a, SHADOW_WRAM_BANK
    ldh [rSVBK], a
    ld a, [bc]                  ; the tile the cell shows
    ld c, a
    ld a, 1
    ldh [rSVBK], a
    ei
    ld a, [hl+]
    cp c
    pop bc
    jr nz, .past
REPT 4
    ld a, [hl+]
    ld [de], a
    inc e
ENDR
    bit FLOAT_MARK, a
    call nz, HeldPalette
    ld a, e
    sub 8
    ld e, a
    jr .next

.skip:
    inc hl
    inc hl
    inc hl
.past:
    inc hl
    inc hl
    inc hl
    inc hl
.next:
    dec b
    jr nz, .entry
    ret

; a = a mark sprite's attribute with a floating palette's fallback, de past it in the shadow OAM: the slot that holds
; the palette, if one does (float.asm).
HeldPalette:
    push bc
    push hl
    ld b, a
    and 7
    inc a
    ld c, a
    ld hl, wHolds
    di
    ld a, FLOAT_WRAM_BANK
    ldh [rSVBK], a

.find:
    ld a, [hl]
    cp c
    jr z, .end
    inc l
    bit 3, l
    jr z, .find
.end:
    ld a, 1
    ldh [rSVBK], a
    ei
    bit 3, l
    jr nz, .none
    ld a, b
    and $F8
    or l
    dec e
    ld [de], a
    inc e
.none:
    pop hl
    pop bc
    ret

; The setup a load left, the mark cells' attributes (from the map after a load or a frame whose
; work was cut short, then those the queue writes), and the raster on or off if a head that
; borrows a slot came or went.
MarkWork:
    ld a, [wStateChange]
    and a
    ret nz
    ldh a, [rLY]
    cp LAST_LINE
    jr c, .in_time
    cp LINES
    jr nc, .in_time

    ; no time to read the queue: every mark cell is redone from the map next frame
    ld hl, wDxFlags
    set DX_HEAL, [hl]
    xor a
    ld [wDxHealNext], a
    ret

.in_time:
    ; paused in the overlay's state: the pose into the base's queue rows, after the overlay's sprites
    ld a, [wState]
    cp MATCH_STATE
    jr nz, .marks
    ldh a, [hScrollY]
    and a
    jr z, .marks
    ld b, 2
    call HasTime
    call nc, Rewrite
.marks:
    ld hl, wDxFlags
    bit DX_SETUP, [hl]
    jr z, .ready
    call MarkReady
    ret c
.ready:
    ld hl, wDxMarks
    ld a, [hl+]
    or [hl]
    ret z
    call MarksTouched
    ld hl, wDxFlags
    res DX_MARKS, [hl]
    jr nc, .flagged
    set DX_MARKS, [hl]
.flagged:
    ld a, [wDxRaster]
    push af
    ld hl, wDxFlags
    bit DX_HEAL, [hl]
    jr z, .queue
    call MarkHeal
    jr nc, .healed

    ; it goes on next frame, unless this queue changes cells it has already done
    ld hl, wDxFlags
    bit DX_MARKS, [hl]
    jr z, .switch
    jr .over

.healed:
    ld hl, wDxFlags
    res DX_HEAL, [hl]
    ld de, wQueue               ; MarkHeal took MarksTouched's de: the whole queue
.queue:
    ld hl, wDxFlags
    bit DX_MARKS, [hl]
    jr z, .switch
    ld b, 4
    call HasTime
    jr c, .cut
IF DX_BANK == HEADS_BANK
    call HeadScan               ; heads.asm
ELSE
    call MarkScan
ENDC
    jr nc, .switch
.cut:
    ld hl, wDxFlags
    set DX_HEAL, [hl]
.over:
    xor a
    ld [wDxHealNext], a
.switch:
    pop af
    ; fall through

; a = wDxRaster before: the raster on or off if its zero-ness changed. If it cannot switch in this
; frame's time, wDxRaster goes back and the cells are redone next frame.
MarkSwitch:
    ld b, a
    and a
    ld a, [wDxRaster]
    jr z, .was_off
    and a
    ret nz
    jr .switch

.was_off:
    and a
    ret z
.switch:
    push bc
    ld hl, wDxMarks
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    inc hl
    inc hl
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    call nz, RasterSwitch
    pop bc
    ret nc
    ld a, b
    ld [wDxRaster], a
    ld hl, wDxFlags
    set DX_HEAL, [hl]
    ret

; The setup a load leaves (MarkSetup), in two steps (wDxHealNext 0, then 1): the mark table and
; rectangle and the heads' tiles in VRAM bank 1; the raster's routine in WRAM bank 2 and a pause
; bar's raster. Out: carry if this frame's lines ran out (that step starts over next frame).
MarkReady:
    call FindState
    jr c, .done
    ld a, [wDxHealNext]
    and a
    jr nz, .raster
    push hl
    ld de, RECORD_MARKS
    add hl, de
    ld a, [hl+]
    ld [wDxMarks], a
    ld e, a
    ld a, [hl]
    ld [wDxMarks + 1], a
    ld d, a
    ld hl, wDxRect
    or e
    jr z, .no_rect
    ld a, e
    add MARKS_RECT
    ld e, a
    adc d
    sub e
    ld d, a
REPT 4
    ld a, [de]
    inc de
    ld [hl+], a
ENDR
    ld hl, wDxMarks
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    call MarkTilesIn
    pop hl
    ret c
    jr .step

.no_rect:
    ld a, $FF                   ; a rectangle no cell is in
    ld [hl+], a
    xor a
    ld [hl+], a
    dec a
    ld [hl+], a
    xor a
    ld [hl], a
    pop hl
.step:
    ld a, 1
    ld [wDxHealNext], a
.raster:
    ld de, RECORD_RASTER
    add hl, de
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    jr z, .done
    inc hl
    inc hl
    ld a, [hl-]
    dec hl
    bit 7, a
    jr nz, .done                ; started at the load
    push af
    call RasterIn
    pop bc
    ret c
    bit 6, b
    jr z, .done
    ld hl, wDxRaster
    set 6, [hl]                 ; a pause bar's: its STAT comes with the bar's
.done:
    ld hl, wDxFlags
    res DX_SETUP, [hl]
    xor a
    ld [wDxHealNext], a
    scf                         ; the heal and this queue's cells wait for next frame
    ret

; hl -> the heads' tiles {db n; dw their bytes (16-byte aligned); dw address x n}: to VRAM bank 1,
; a general DMA of one in each HBlank. Out: carry if this frame's lines ran out.
MarkTilesIn:
    ld a, [hl+]
    and a
    ret z
    ld b, a
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a

.tile:
    call StatClear
    push bc
    ld b, 2
    call HasTime
    pop bc
    ret c
    ld a, d
    ldh [rHDMA1], a
    ld a, e
    ldh [rHDMA2], a
    ld a, [hl+]
    ld c, a
    ld a, [hl+]
    ldh [rHDMA3], a
    ld a, c
    ldh [rHDMA4], a
    di
    ld a, 1
    ldh [rVBK], a
    WAIT_HBLANK
    xor a
    ldh [rHDMA5], a             ; one 16-byte block, while the CPU waits
    ldh [rVBK], a
    ei
    ld a, e
    add 16
    ld e, a
    adc d
    sub e
    ld d, a
    dec b
    jr nz, .tile
    and a
    ret

; hl = the raster info: its routine and data to WRAM bank 2, sixteen bytes at a time with
; interrupts off (no STAT runs it then; the stack stays out of it). Out: carry if this frame's
; lines ran out.
RasterIn:
    ld de, INFO_SIZE
    add hl, de
    ld c, [hl]
    inc hl
    ld de, wRaster

.chunk:
    call StatClear
    push bc
    ld b, 2
    call HasTime
    pop bc
    ret c
    ld a, c
    cp 16
    jr c, .size
    ld a, 16
.size:
    ld b, a
    di
    ld a, RASTER_WRAM_BANK
    ldh [rSVBK], a

.byte:
    ld a, [hl+]
    ld [de], a
    inc de
    dec c
    dec b
    jr nz, .byte
    ld a, 1
    ldh [rSVBK], a
    ei
    inc c
    dec c
    jr nz, .chunk
    and a
    ret

; b = lines a step needs. Out: carry if it would not end by LAST_LINE (in the VBlank lines a
; whole frame is still ahead; with the LCD off there is no deadline).
HasTime:
    ldh a, [rLCDC]
    add a
    jr nc, .ahead
    ldh a, [rLY]
    cp LINES
    jr nc, .ahead
    add b
    cp LAST_LINE + 1
    ccf
    ret

.ahead:
    and a
    ret

; Waits while a STAT is due within three lines, so that the di region after it cannot hold it
; back: the raster's routine needs its STAT on time.
StatClear:
    push bc
.wait:
    ldh a, [rIE]
    and 2
    jr z, .done
    ldh a, [rLY]
    ld b, a
    ldh a, [rLYC]
    sub b
    dec a
    cp 3
    jr c, .wait
.done:
    pop bc
    ret

; b = column, c = row. Out: hl = the map address. Keeps bc, de.
CellAddress:
    ld l, c
    ld h, 0
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl
    ld a, l
    add b
    ld l, a
    ld a, h
    adc HIGH($9800)
    ld h, a
    ret

; b = column, c = row. Out: a = the map's tile there; carry if no time is left for the read.
MapTile:
    call CellAddress
    ldh a, [rLCDC]
    add a
    jr nc, .now
    call StatClear
    push bc
    ld b, 2
    call HasTime
    pop bc
    ret c
    di
    WAIT_HBLANK
    ld a, [hl]
    ei
    and a
    ret

.now:
    ld a, [hl]
    and a
    ret

; hl = a map address, a = its attribute, written in VRAM bank 1. Out: carry if no time is left.
; Keeps bc. StatClear and HasTime (b = 2) are written out here: the mark rows' writes come many
; to a frame (all three marks over again after a miss).
PutAttr:
    ld d, a
    ldh a, [rLCDC]
    add a
    jr nc, .now

.clear:
    ldh a, [rIE]
    and 2
    jr z, .time
    ldh a, [rLY]
    ld e, a
    ldh a, [rLYC]
    sub e
    dec a
    cp 3
    jr c, .clear                ; a STAT due within three lines
.time:
    ldh a, [rLY]
    cp LINES
    jr nc, .go
    cp LAST_LINE - 1
    ccf
    ret c
.go:
    di
    WAIT_HBLANK
.write:
    ld a, 1
    ldh [rVBK], a
    ld [hl], d
    xor a
    ldh [rVBK], a
    ei
    ret

.now:
    ld a, 1
    ldh [rVBK], a
    ld [hl], d
    xor a
    ldh [rVBK], a
    ret

; Waits until this frame has drawn the mark rows: an attribute written now shows from the next
; frame, with the tile the queue brings. Out: carry if LAST_LINE has come. Keeps bc, hl.
AfterRows:
    ldh a, [rLCDC]
    add a
    ret nc
    push bc
    ld a, [wDxRect + 3]
    inc a
    add a
    add a
    add a
    ld b, a                     ; the first line below the rows

.wait:
    ldh a, [rLY]
    cp LINES
    jr nc, .wait                ; the next frame draws them
    cp b
    jr c, .wait
    pop bc
    cp LAST_LINE
    ccf
    ret

; b = column, c = row of a cell in the mark rectangle, a = the tile the map gets there. Sets or
; clears the bit of the position the cell stands for. Out: carry if an attribute is to be written:
; a = the attribute, hl = the address. Keeps bc.
CellAttr:
    push de
    ld d, a
    ld hl, wDxRect + 2
    ld a, c
    sub [hl]
    ld e, a                     ; rows below the first
    ld hl, wDxMarks
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    push hl
    ld a, l
    add MARKS_WIDTH
    ld l, a
    adc h
    sub l
    ld h, a
    ld h, [hl]
    xor a
    inc e

.rows:
    dec e
    jr z, .columns
    add h
    jr .rows

.columns:
    add b
    ld hl, wDxRect
    sub [hl]
    pop hl
    add a
    add MARKS_CELLS
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    jr z, .none
    ld a, d
    push bc
    call CellLookup
    pop bc
    jr nc, .none
    ld d, a
    call CellAddress
    ld a, d
    pop de
    scf
    ret

.none:
    pop de
    and a
    ret

; hl = a mark cell's map address, a = the tile it gets: noted in the cell's shadow (WRAM bank 3, laid
; out as the map). Out: z if the shadow had that tile already. Keeps bc, de, hl.
ShadowSwap:
    push de
    ld d, a
    ld a, h
    add HIGH(wShadow - $9800)
    ld h, a
    di
    ld a, SHADOW_WRAM_BANK
    ldh [rSVBK], a
    ld e, [hl]
    ld [hl], d
    ld a, 1
    ldh [rSVBK], a
    ei
    ld a, h
    sub HIGH(wShadow - $9800)
    ld h, a
    ld a, e
    cp d
    pop de
    ret

; hl -> a cell's entry {db position bit, tiles; db tile, attribute, flags per tile}, a = the tile
; the map gets there. Sets or clears the position's bit. Out: carry if an attribute is to be
; written: a = the attribute.
CellLookup:
    ld d, a
    ld a, [hl+]
    ld c, a
    ld a, [hl+]
    ld e, a

.find:
    ld a, [hl+]
    cp d
    jr z, .found
    inc hl
    inc hl
    dec e
    jr nz, .find
    and a
    ret

.found:
    ld a, [hl+]
    ld d, a
    ld e, [hl]                  ; flags
    inc c
    dec c
    jr z, .written
    ld hl, wDxRaster
    ld a, c
    cpl
    and [hl]
    bit MARK_BORROWS, e
    jr z, .clear
    or c
.clear:
    ld [hl], a
.written:
    ld a, e
    and 1 << MARK_WRITE
    ret z
    ld a, d
    scf
    ret

; Every mark cell's attribute from the tile the map holds, from cell wDxHealNext on. Out: carry
; if LAST_LINE came first (wDxHealNext is where it goes on).
MarkHeal:
    ld b, 4                     ; before the walk to where it left off
    call HasTime
    ret c
    ld a, [wDxRect + 2]
    ld c, a
    ld a, [wDxRect]
    ld b, a
    ld a, [wDxHealNext]
    ld e, a
    and a
    jr z, .cell

.skip:
    call .step
    jr nc, .over                ; past the last cell
    dec e
    jr nz, .skip
.cell:
    push bc
    ld b, 4                     ; its read, its attribute and its write
    call HasTime
    pop bc
    ret c
    call MapTile
    ret c
    push af
    call ShadowSwap
    pop af
    call CellAttr
    jr nc, .next
    call PutAttr
    ret c
.next:
    ld hl, wDxHealNext
    inc [hl]
    call .step
    jr c, .cell

.over:
    xor a
    ld [wDxHealNext], a
    ret
; to the next cell, row by row. Out: carry if there is one.
.step:
    ld a, [wDxRect + 1]
    cp b
    jr z, .row
    inc b
    scf
    ret

.row:
    ld a, [wDxRect + 3]
    cp c
    ret z
    inc c
    ld a, [wDxRect]
    ld b, a
    scf
    ret

; de -> an entry of the queue the next VBlank flushes (the first MarksTouched found that can write a
; mark cell, or the queue's start): each mark cell it and the entries after it write gets the
; attribute of its tile. Out: carry if LAST_LINE came first.
MarkScan:
    ld h, d
    ld l, e
.entry:
    ldh a, [rLY]
    cp LAST_LINE
    jr c, .in_time
    cp LINES
    jr nc, .in_time
    scf                         ; from LAST_LINE to the VBlank
    ret

.in_time:
    ld a, [hl+]
    and a
    ret z
    ld d, a
    ld a, [hl+]
    ld e, a                     ; de = the map address
    ld a, [hl+]                 ; mode << 6 | count, hl -> its bytes
    push hl
    ld b, a
    and $3F
    jr z, .next
    ld c, a
    ld a, d
    sub HIGH($9800)
    cp 4
    jr nc, .next                ; not the map at $9800
    ld a, b
    rlca
    rlca
    and 3
    ld b, a                     ; mode
    call EntryInRect
    jr nc, .next
    pop hl
    push hl
    call EntryCells
    jr c, .late
.next:
    pop hl
    dec hl
    ld a, [hl+]
    cp $C0
    jr nc, .fill
    and $3F
    jr z, .page
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    jr .entry

.page:
    inc h                       ; a count of 0 is 256
    jr .entry
.fill:
    inc hl
    jr .entry
.late:
    pop hl
    scf
    ret

; The queue the next VBlank flushes. Out: carry if an entry can write a mark cell, de -> the first
; such entry (or carry if the lines ran out before the end). Most entries start below the mark rows
; and cost a few instructions.
MarksTouched:
    ld a, [wDxRect + 3]
    inc a
    ld c, a                     ; the first row below the rectangle
    ld hl, wQueue

.entry:
    ldh a, [rLY]
    cp LAST_LINE
    jr nc, .late
.go:
    ld a, [hl+]
    sub HIGH($9800)
    jr c, .low                  ; the end, or tiles
    cp 4
    jr nc, .skip
    add a
    add a
    add a
    ld b, a
    ld a, [hl]
    swap a
    rrca
    and 7
    or b
    cp c
    jr nc, .skip                ; it starts below the rectangle
    ld a, [hl+]
    and 31
    add [hl]                    ; its first column + (its mode << 6 | its cells)
    dec hl
    ld b, a
    ld a, [wDxRect]
    cp b
    jr nc, .skip                ; it goes across and ends left of the rectangle
    dec hl
    push hl
    push bc
    ld d, [hl]
    inc hl
    ld e, [hl]
    inc hl
    ld a, [hl]
    ld b, a
    and $3F
    jr z, .not
    ld c, a
    ld a, b
    rlca
    rlca
    and 3
    ld b, a
    call EntryInRect
    jr c, .yes

.not:
    pop bc
    pop hl
    inc hl
.skip:
    inc hl
    ld a, [hl+]
    cp $40
    jr nc, .other
    and a
    jr z, .page

.add:
    add l
    ld l, a
    jr nc, .entry
    inc h
    jr .entry

.other:
    cp $C0
    jr nc, .fill
    and $3F
    jr nz, .add
.page:
    inc h
    jr .entry
.fill:
    inc hl
    jr .entry

.low:
    add HIGH($9800)
    jr nz, .skip
    and a                       ; the end
    ret

.late:
    cp LINES
    jr nc, .go
    ld d, h
    ld e, l
    scf
    ret

.yes:
    pop bc
    pop hl
    ld d, h
    ld e, l
    scf
    ret

; de = an entry's first map address, b = its mode, c = its cells. Out: carry if they can meet the
; mark rectangle (across for modes 0-1, down for 2-3). Keeps bc, de.
EntryInRect:
    ld a, e
    and 31                      ; its first column
    bit 1, b
    jr nz, .down
    ld l, a
    add c
    ld h, a                     ; one past its last column
    ld a, [wDxRect + 1]
    cp l
    jr c, .no                   ; it starts right of the rectangle
    ld a, [wDxRect]
    cp h
    jr nc, .no                  ; it ends left of it
    call EntryRow
    ld hl, wDxRect + 2
    cp [hl]
    jr c, .no                   ; above it
    inc hl
    ld l, [hl]
    cp l
    jr z, .yes
    jr nc, .no                  ; below it
.yes:
    scf
    ret

.down:
    ld hl, wDxRect
    cp [hl]
    jr c, .no
    inc hl
    ld l, [hl]
    cp l
    jr z, .column
    jr nc, .no
.column:
    call EntryRow
    ld hl, wDxRect + 3
    ld l, [hl]
    cp l
    jr z, .yes
    jr c, .yes                  ; it starts above the rectangle's last row
.no:
    and a
    ret

; de = a map address at $9800. Out: a = its row.
EntryRow:
    ld a, d
    and 3
    add a
    add a
    add a
    push bc
    ld b, a
    ld a, e
    swap a
    rrca
    and 7
    or b
    pop bc
    ret

; de = an entry's first map address, hl -> its bytes, b = its mode, c = its cells: the cells in the
; mark rectangle get their attributes. Out: carry if LAST_LINE came first. An across entry that
; runs past column 31 is taken as ending there (the mark rows never meet such an entry's rest).
EntryCells:
    ld a, b
    cp 2
    jp z, EntryCellsDown
    ld a, e
    and 31
    push af                     ; its first column
    xor e
    ld e, a
    pop af
    push de                     ; the frame: the row's map address at [sp + 2]
    push af
    call EntryRow
    pop de                      ; d = its first column
    push hl
    push bc
    push de

    ; the row's cell entries, from where column 0's would be: MARKS_CELLS + 2 * ((row - y0) * w - x0)
    ld hl, wDxRect + 2
    sub [hl]
    ld c, a
    ld hl, wDxMarks
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld de, MARKS_WIDTH
    add hl, de
    ld b, [hl]
    inc hl
    xor a
    inc c

.rows:
    dec c
    jr z, .row
    add b
    jr .rows

.row:
    ld e, a
    add hl, de
    add hl, de
    ld a, [wDxRect]
    add a
    ld e, a
    ld a, l
    sub e
    ld l, a
    ld a, h
    sbc d
    ld h, a
    pop de
    pop bc
    ld a, b
    ld b, d                     ; its first column
    pop de
    push hl                     ; the frame: the cell entries' base at [sp]
    ld h, d
    ld l, e                     ; its bytes
    ld e, 1
    cp 3
    jr nz, .step
    dec e                       ; a fill's one byte serves every cell
.step:
    ld a, [wDxRect]
    sub b
    jr c, .clip
    jr z, .clip
    ld d, a                     ; the cells left of the rectangle
    ld a, c
    sub d
    ld c, a
    ld a, [wDxRect]
    ld b, a
    dec e
    inc e
    jr z, .clip
    ld a, l
    add d
    ld l, a
    adc h
    sub l
    ld h, a

.clip:
    ld a, [wDxRect + 1]
    sub b
    inc a
    cp c
    jr nc, .cell
    ld c, a
.cell:
    ldh a, [rLY]
    cp LAST_LINE - 2            ; its lookup and its write
    jr c, .in_time
    cp LINES
    jr c, .late
.in_time:
    push hl
    push de
    push bc
    ld d, [hl]                  ; the tile
    ld hl, sp + 8
    ld a, [hl+]
    or b
    ld e, a
    ld h, [hl]
    ld l, e                     ; the cell's map address

    ; ShadowSwap, written out
    ld a, h
    add HIGH(wShadow - $9800)
    ld h, a
    di
    ld a, SHADOW_WRAM_BANK
    ldh [rSVBK], a
    ld e, [hl]
    ld [hl], d
    ld a, 1
    ldh [rSVBK], a
    ei
    ld a, h
    sub HIGH(wShadow - $9800)
    ld h, a
    ld a, e
    cp d
    jr z, .next                 ; its attribute was set for this tile already
    push hl
    ld hl, sp + 8
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld a, b
    add a
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    jr z, .no_entry
    ld a, d
    call CellLookup
    jr nc, .no_entry
    ld d, a
    pop hl
    call AfterRows
    jr c, .late_cell
    ld a, d
    call PutAttr
    jr c, .late_cell
    jr .next

.no_entry:
    pop hl
.next:
    pop bc
    pop de
    pop hl
    ld a, l
    add e
    ld l, a
    adc h
    sub l
    ld h, a
    inc b
    dec c
    jr nz, .cell
    add sp, 4
    and a
    ret

.late_cell:
    add sp, 6
.late:
    add sp, 4
    scf
    ret

; EntryCells for a down entry, cell by cell.
EntryCellsDown:
.cell:
    push bc
    ld b, 3                     ; its lookup and its write
    call HasTime
    pop bc
    ret c
    push bc
    push de
    push hl
    ld a, e
    and 31
    ld b, a
    call EntryRow
    ld c, a
    ld hl, wDxRect
    ld a, b
    cp [hl]
    jr c, .skip
    inc hl
    ld a, [hl+]
    cp b
    jr c, .skip
    ld a, c
    cp [hl]
    jr c, .skip
    inc hl
    ld a, [hl]
    cp c
    jr c, .skip
    pop hl
    push hl
    ld d, [hl]                  ; the tile
    call CellAddress
    ld a, d
    call ShadowSwap
    jr z, .skip
    ld a, d
    call CellAttr
    jr nc, .skip
    push af
    call AfterRows
    jr c, .late_attr
    pop af
    call PutAttr
    jr c, .late

.skip:
    pop hl
    pop de
    pop bc
    ld a, b
    cp 3
    jr z, .same                 ; a fill's one byte
    inc hl
.same:
    cp 2
    jr nc, .down
    inc de
    jr .more

.down:
    ld a, e
    add 32
    ld e, a
    adc d
    sub e
    ld d, a
.more:
    dec c
    jr nz, .cell
    and a
    ret

.late_attr:
    pop af
.late:
    pop hl
    pop de
    pop bc
    scf
    ret

; hl = the state's raster info: on or off as the first head that borrows a slot comes or the last
; goes, the colors showing from the frame the queue brings the head in or takes it away (at once
; after a frame with the LCD off). Out: carry if this frame has too few lines left.
RasterSwitch:
    ldh a, [rLCDC]
    add a
    jr nc, .lines_ok
    push bc
    ld b, 8                     ; three chunks and the waits
    call HasTime
    pop bc
    ret c
.lines_ok:
    ld a, [hl+]
    ld b, a                     ; line A-1
    ld a, [hl+]
    ld c, a                     ; line B-1
    inc hl
    ld a, [wDxRaster]
    and a
    jr z, .off
    ldh a, [rLCDC]
    add a
    jr c, .on

    ; LCD off: line A-1 armed for the first frame, the top's colors. A game picked up from its
    ; Interrupt Save starts paused: its bar's split comes first, and arms line A-1.
    ldh a, [hScrollY]
    and a
    ld a, [wPauseLine]
    jr nz, .first
    ld a, b
.first:
    ld [wPauseLine], a
    ldh [rLYC], a
    ldh a, [rIE]
    or 2
    ldh [rIE], a
    jr .top

.on:
    di
    ldh a, [rIE]
    bit 1, a
    jr nz, .stat_on             ; the pause bar's STAT
    or 2
    ldh [rIE], a
    ldh a, [rIF]
    and ~2
    ldh [rIF], a                ; the LY=LYC flag of a STAT that was off
.stat_on:
    ldh a, [hScrollY]
    and a
    jr nz, .bar_on              ; the pause bar's LYC stays; the raster takes line A-1 after it
    ld a, b
    ld [wPauseLine], a
.bar_on:
    ldh a, [rLY]
    cp LINES
    jr nc, .early               ; after a late frame: this frame still shows no head
    ld d, a
    ldh a, [rLYC]
    cp d
    jr z, .after_lyc
    jr nc, .pending             ; the bar's split is still to come, and arms line A-1
.after_lyc:
    ld a, d
    inc a
    cp c
    jr nc, .after_b
    ld a, c                     ; line B-1 still to come: its STAT puts the top's colors in
    ldh [rLYC], a

.pending:
    ei
    and a
    ret

.early:
    ldh a, [hScrollY]
    and a
    jr nz, .after_b             ; the bar's split keeps LYC
    ld a, b                     ; the top's colors now, above any head; line A-1 brings the scene's
    ldh [rLYC], a
.after_b:
    ei

.wait_b:
    ldh a, [rLY]
    cp c
    jr c, .wait_b
.top:
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    jr WriteList

.off:
    ldh a, [rLCDC]
    add a
    jr nc, .scene
.wait_a:                        ; the heads' rows drawn in a frame that shows them
    ldh a, [rLY]
    cp LINES
    jr nc, .wait_a
    and a
    jr z, .wait_a               ; line 0 (dec would wrap past line A-1)
    dec a
    cp b
    jr c, .wait_a
    di
    ldh a, [hScrollY]
    and a
    jr nz, .bar_off             ; while the pause bar is out its STAT stays on
    ldh a, [rIE]
    and ~2
    ldh [rIE], a
    xor a
    ld [wPauseLine], a
.bar_off:
    ei

.scene:
    inc hl
    inc hl
    ld a, [hl+]
    ld h, [hl]
    ld l, a

    ; the scene's colors, which line B-1's STAT may have replaced

; hl -> chunks {BCPS, 6 bytes}, 0 at the end: each in a whole HBlank of its own (or at once in
; VBlank) with interrupts off around it, or at once with the LCD off. Out: carry clear.
WriteList:
    ld c, LOW(rBCPD)
.chunk:
    ld a, [hl+]
    and a
    ret z
    ld b, a
    ldh a, [rLCDC]
    add a
    jr nc, .now
    call StatClear
    di
    ld a, b
    ldh [rBCPS], a
    WAIT_HBLANK
REPT 6
    ld a, [hl+]
    ldh [c], a
ENDR
    ei
    jr .chunk

.now:
    ld a, b
    ldh [rBCPS], a
REPT 6
    ld a, [hl+]
    ldh [c], a
ENDR
    jr .chunk
