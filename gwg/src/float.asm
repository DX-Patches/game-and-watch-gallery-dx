; Game & Watch Gallery DX - colors beyond the eight palettes of each kind (gwg/floats.py makes the data). Once a frame,
; after the frame's sprites are in the shadow OAM:
; - sprites over map cells, showing the game's own tile there in an OBJ palette (Fire's corner icon);
; - cell attributes and a background palette for a map write the queue holds (Fire's GAME OVER);
; - floating OBJ palettes, at most two a state: OAM bit 4 (unused in color mode) marks an entry that wants one, its
;   palette bits name the fallback. Each goes into a slot the next frame's sprites leave free, from FLOAT_LINE on, as no
;   sprite shows below it; with no slot free, or late in the frame, its entries keep the fallback.

INCLUDE "common.inc"
INCLUDE "attrs.inc"
INCLUDE "banks.inc"

; WRAM bank 4 (FLOAT_WRAM_BANK):
DEF wWriteN  EQU $D008          ;   this frame's palette writes, then per write its slot and its
DEF wWrite   EQU $D009          ;   source (0 the slot's own colors, 1 or 2 a floating palette)
DEF wLastFrame EQU $D010        ;   wFrameCount when this ran last
; Plan's working copy, on the stack
DEF P_HOLDS  EQU 0              ; wHolds
DEF P_T1     EQU 8              ; the slots the two floating palettes get (their fallback: none)
DEF P_T2     EQU 9
DEF P_N1     EQU 10             ; non-zero when the next frame's entries want them
DEF P_N2     EQU 11
DEF P_WN     EQU 12             ; wWriteN, then wWrite
DEF P_SIZE   EQU 20
DEF FLOAT_LINE EQU 139          ; the last sprite line is 138 (Fire): writes start in this HBlank
DEF FLOAT_SCAN EQU 126          ; from this line on, no time to see which slots the OAM leaves free,
DEF SCAN_END   EQU 130          ; a scan that ends from this line on leaves Plan no time
DEF KEEP_END   EQU 142          ; and from this one none to give the entries last frame's slots
DEF KEEP_NEAR  EQU 8            ; as many entries as Peach and her heart have, and their neighbor
DEF KEEP_MARKED EQU 6           ; the same from the first marked one on, the last entry but two or an earlier one
DEF SCAN_SIZE  EQU 18           ; bytes the scan takes for an entry
DEF OAM_HOLES  EQU 16 * 4       ; Fire's carriers are among the first entries
DEF RULES_LATE EQU 124          ; from this line on, too late to walk the queue
DEF FLOAT_LATE EQU 134          ; from this line on, too late to plan
DEF PLAN_END   EQU 136          ; a plan done later is dropped: the retag (at most 3 lines) and the
                                ; writes (from line 139, 3 lines) must end before the VBlank
DEF MAX_WRITES EQU 3            ; one HBlank each, from FLOAT_LINE: done by line 142
DEF WRITE_LINES EQU 5
DEF MISS_CELL  EQU HEADS + HEAD_COLUMNS - 2 ; Fire's first miss mark, the rightmost; the next is 2 to its left
DEF MISS_LATE  EQU 80           ; after its rows
DEF MISS_BIT   EQU %100         ; its position's bit in wDxRaster; the next's is the one below

; a state's floats: db the two fallbacks ($FF: none), their bits; 6 bytes each: their colors 1-3;
; 8 bytes: the slots they may take, in order ($FF ends); 8 x 6 bytes: each slot's own colors 1-3
DEF FL_C1    EQU 3
DEF FL_C2    EQU 9
DEF FL_PREF  EQU 15
DEF FL_OWN   EQU 23

; after the overlay's code and data (the linker's overlay file wants fixed addresses)
SECTION "float", ROMX[$6000], BANK[DX_OVERLAY_BANK]
AttrBit:                        ; per OAM attribute, the bit of its palette's slot
FOR I, 256
    db 1 << (I & 7)
ENDR

; in the bank's free space between the overlay (it ends near $4E60) and the gauges, where it has room to grow
PUSHS
SECTION "float data", ROMX[$5400], BANK[DX_OVERLAY_BANK]
INCLUDE "float_data.inc"        ; FloatIndex first, on a 128-byte boundary
POPS

; From EngineMarks, after MarkSprites, once a frame. Every state with a record in FloatIndex.
FloatFrame::
    ld a, [wStateChange]
    and a
    ret nz
    ld a, [wFrameCount]
    ld hl, wDxFrame
    cp [hl]
    ret nz                      ; a VBlank came meanwhile: the idle hook does the new frame's work

    ; a frame whose idle work never ran left its queue unread: every mark cell is redone from the map
    ldh a, [rIE]                ; the pause bar's edge comes on a STAT; a call takes a quarter of a line
    and 2
    ld a, 1
    call nz, StatClearFor
    ld a, [wFrameCount]
    ld c, a
    di
    ld a, FLOAT_WRAM_BANK
    ldh [rSVBK], a
    ld a, [wLastFrame]
    ld b, a
    ld a, c
    ld [wLastFrame], a
    ld a, 1
    ldh [rSVBK], a
    ei
    ld a, c
    sub b
    dec a
    jr z, .every_frame
    ld hl, wDxFlags
    set DX_HEAL, [hl]
    xor a
    ld [wDxHealNext], a         ; from the first cell: the unread queue may have changed any of them
.every_frame:
    ld a, [wState]
    cp 64
    ret nc
    add a
    add LOW(FloatIndex)
    ld l, a
    ld h, HIGH(FloatIndex)
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    ret z
    ldh a, [rLY]
    cp LINES - 2
    jr c, .in_time
    cp LINES
    ret c                       ; too near the VBlank for any of it
.in_time:
    inc hl                      ; past the cell sprites (FloatSprites)
    inc hl
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    push hl
    or e
    call nz, Rules
    pop hl
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    ret z
    jp Write

; From FrameOverlay (overlay.asm), before the marks: the cell sprites and the floating palettes, whose colors go in last
; (Write).
FloatSprites::
    ld a, [wStateChange]
    and a
    ret nz
    ldh a, [rLY]
    cp LINES
    jr nc, .ahead
    cp LINES - 3
    ret nc                      ; nothing here may hold up the VBlank: the game's tile writes there are timed close
.ahead:
    ld a, [wFrameCount]
    ld hl, wDxFrame
    cp [hl]
    ret nz                      ; a VBlank came meanwhile: the idle hook does the new frame's work
    ld a, [wState]
    cp GAUGE_STATE
    call z, Gauges
    ld a, [wState]              ; Record's lookup, without its call: near the VBlank a few cycles cost a cell its HBlank
    cp 64
    ret nc
    add a
    add LOW(FloatIndex)
    ld l, a
    ld h, HIGH(FloatIndex)
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    ret z
    ld a, [wHole]
    rrca                        ; CELLS_IN
    push hl
    call nc, CellSprites.record ; unless the companions' pass has placed them
    pop hl
    ld a, [wHole]
    cp CELLS_IN | PALETTES_IN
    ret z
    call Started
    ret z
    ldh a, [rLY]
    cp FLOAT_SCAN
    jp c, Floats
    cp LINES
    jp nc, Floats

.held:
    ; the game's marked entries: without time for a plan, a palette is as good where last frame had it
    ldh a, [hOamNext]
    sub 1
    ret c
    ld h, HIGH(wShadowOam)
    ld l, a
    ld bc, 0                    ; HeldSlot's: b = the fallback + 1 looked up last

.keep:
    ldh a, [rLY]
    cp KEEP_END
    ret nc
REPT 4
    bit FLOAT_MARK, [hl]
    call nz, KeepSlot
    ld a, l
    sub 4
    ret c
    ld l, a
ENDR
    jr .keep

; Out: nz if one of the game's last entries, where Peach's are, is marked, hl -> the attribute of the last such one.
NearMarked:
    ldh a, [hOamNext]
    dec a
    ld h, HIGH(wShadowOam)
    ld l, a
REPT KEEP_NEAR
    bit FLOAT_MARK, [hl]
    ret nz
    ld a, l
    sub 4
    jr c, .none
    ld l, a
ENDR
.none:
    xor a
    ret

; From the companions' pass, while no slot holds Peach's pink: the plan at once.
; Out: carry if a slot gets it this frame.
PinkFirst::
    call Record
    ret z
    call Started
    ret z
    call Floats
    di
    ld a, FLOAT_WRAM_BANK
    ldh [rSVBK], a
    ld a, [wWriteN]
    ld b, a
    ld a, 1
    ldh [rSVBK], a
    ei
    xor a
    cp b
    ret

; From the companions' pass: last frame's palettes for the game's last entries. Out: z if none of them is marked.
KeepNear::
    call NearMarked             ; first, as Started can wait a line or two
    ret z
    ld b, l
    push bc
    call Record
    call Started
    pop hl
    ld l, h
    ld h, HIGH(wShadowOam)
    ld bc, 0
REPT KEEP_MARKED
    bit FLOAT_MARK, [hl]
    call nz, KeepSlot
    ld a, l
    sub 4
    jr c, .end
    ld l, a
ENDR
.end:
    ld a, b
    and a
    ret

; b = the game's count of misses, a = the one the marks show. When Peach takes one, its head's cells get the attribute
; of the empty tile that this frame's queue brings: under the head's palette that is a white square, and in the game's
; busiest frames the marks' own work comes too late for it, for a second at times. Keeps c, de, hl.
MissChange::
    cp b
    push bc
    push hl
    push de
    jr c, .noted                ; one more: its head comes later, in a quiet scene
    ld c, a
    ldh a, [rLY]
    sub MISS_LATE
    cp LINES - MISS_LATE
    jr nc, .noted               ; early: the marks' work comes in time, and knows to wait until the head is drawn

.head:
    dec c                       ; from the last miss back: 0 is the rightmost
    ld a, c
    add a
    cpl
    add LOW(MISS_CELL) + 1
    ld l, a
    ld h, HIGH(MISS_CELL)
    call EmptyCells
    jr c, .late
    ld a, l
    add 32
    ld l, a
    call EmptyCells
    jr c, .late

    ; its position's bit
    ld e, c
    inc e
    ld a, MISS_BIT
.bit:
    dec e
    jr z, .clear
    rrca
    jr .bit

.clear:
    cpl
    ld hl, wDxRaster
    and [hl]
    ld [hl], a
    ld a, c
    cp b
    jr nz, .head
.noted:
    ld a, b
    and 3
    rrca
    rrca
    ld b, a
    ld hl, wDxFlags
    ld a, [hl]
    and ~DX_MISSES & $FF
    or b
    ld [hl], a
.late:                          ; next frame, then
    pop de
    pop hl
    pop bc
    ret

; hl = the map address of two mark cells side by side: the empty tile's attribute, 0, and their shadows its tile, 0.
; Out: carry if there is no time. Keeps bc, hl.
EmptyCells:
    ld a, 2
    call StatClearFor
    ldh a, [rLY]
    sub KEEP_END
    cp LINES - KEEP_END
    ret c
    di
    WAIT_HBLANK
    ld a, 1
    ldh [rVBK], a
    xor a
    ld [hl+], a
    ld [hl-], a
    ldh [rVBK], a
    ld a, h
    add HIGH(wShadow - $9800)
    ld h, a
    ld a, SHADOW_WRAM_BANK
    ldh [rSVBK], a
    xor a
    ld [hl+], a
    ld [hl-], a
    ld a, 1
    ldh [rSVBK], a
    ei
    ld a, h
    sub HIGH(wShadow - $9800)   ; no carry
    ld h, a
    ret

; Out: hl -> the state's record, z if it has none.
Record:
    ld a, [wState]
    cp 64
    jr nc, .none
    add a
    add LOW(FloatIndex)
    ld l, a
    ld h, HIGH(FloatIndex)
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    ret

.none:
    xor a
    ret

; hl -> the state's record. Out: hl -> its floats, z if it has none; no palette writes this frame yet.
Started:
REPT 4
    inc hl                      ; past the cell sprites and the rules
ENDR
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    ret z
    ldh a, [rIE]
    and 2
    ld a, 1
    call nz, StatClearFor
    ld a, [wDxFlags]
    ld c, a
    di
    ld a, FLOAT_WRAM_BANK
    ldh [rSVBK], a
    xor a
    ld [wWriteN], a
    bit DX_FLOAT_START, c
    jr z, .started

    ; a load has put every slot's own colors back
    ld de, wHolds
REPT 8
    ld [de], a
    inc e
ENDR
.started:
    inc a
    ldh [rSVBK], a
    ei
    res DX_FLOAT_START, c
    ld a, c
    ld [wDxFlags], a
    or h                        ; nz
    ret

; The state's cell sprites, from here or from the companions' pass, after the figures that keep theirs first.
CellSprites::
    ldh a, [rLY]
    cp LINES
    jr nc, .in_time
    cp LINES - 3
    ret nc                      ; too near the VBlank
.in_time:
    call Record
    ret z
.record:
    ld a, [hl+]
    ld e, a
    ld d, [hl]
    or d
    ret z
    jp Sprites

; hl -> the state's floats
Floats:
    push hl

    ; the entries end at the first free one after the game's: the engine's own come right after those
    ldh a, [hOamNext]
    ld l, a
    ld h, HIGH(wShadowOam)
.last:
    ld a, l
    cp OAM_END
    jr nc, .end
    ld a, [hl]
    and a
    jr z, .end
    ld a, l
    add 4
    ld l, a
    jr .last

.end:
    ld b, l

    ; the scan takes about three lines for each 16 entries
    ld a, l
    swap a
    and $0F
    ld c, a
    srl c
    srl c
    sub c
    ld c, a
    ldh a, [rLY]
    cp LINES
    jr nc, .in_time
    add c
    cp SCAN_END
    jr c, .in_time
    pop hl
    jp FloatSprites.held

.in_time:
    ld hl, 0
    push hl                     ; under the marked entries' addresses

    ; the scan is unrolled for a full OAM: past the entries there are fewer
    ld l, b
    ld a, OAM_END
    sub l
    rrca
    rrca
    ld l, a
    ld h, 0
    add hl, hl
    ld d, h
    ld e, l
REPT 3
    add hl, hl
ENDR
    add hl, de                  ; SCAN_SIZE bytes for each
    ld de, .scan
    add hl, de
    push hl
    ld h, HIGH(wShadowOam)
    ld l, b
    dec l                       ; the last entry's attribute
    ld bc, 0                    ; b: fallbacks of marked entries; c: slots of the others
    ld d, HIGH(AttrBit)
    ret
; a = a marked entry's bit, hl = its address - 1. Out: a = 0. Keeps c, d.
.marked:
    or b
    ld b, a
    pop de
    push hl
    push de
    ld d, HIGH(AttrBit)
    xor a
    ret

.scan:
FOR I, OAM_END / 4
    ld a, [hl-]
    ld e, a
    dec l
    dec l
    ld a, [hl-]
    dec a
    cp 159
    jr nc, .entry\@             ; Y 0 or below the screen
    ld a, [de]
    bit FLOAT_MARK, e
    call nz, .marked
    or c
    ld c, a
.entry\@:
ENDR
.scanned:
ASSERT .scanned - .scan == SCAN_SIZE * OAM_END / 4
    ld a, [wDxRaster]
    and $3F
    jr z, .no_head

    ; a miss mark's head that borrows a slot shows: its sprites (attrs_engine.asm) may want one
    ld hl, sp + 0
.record:
    ld a, [hl+]
    or [hl]
    inc hl
    jr nz, .record
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    inc hl
    inc hl
    ld a, [hl]
    or b
    ld b, a
.no_head:
    ld a, b
    and a
    jr nz, .wanted

    ; nobody wants one: nothing to do unless a slot that holds one is wanted back
    ld a, 1
    call StatClearFor
    di
    ld a, FLOAT_WRAM_BANK
    ldh [rSVBK], a
    ld hl, wHolds
REPT 8
    ld a, [hl+]
    cp 1
    rr e                        ; carry: this slot holds its own colors
ENDR
    ld a, 1
    ldh [rSVBK], a
    ei
    ld a, e
    cpl
    and c
    jr nz, .wanted
    pop hl
    pop hl
    ret

.wanted:
    ; the record, from under the marked entries
    ld hl, sp + 0
.under:
    ld a, [hl+]
    or [hl]
    inc hl
    jr nz, .under
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    push bc

    ; the state's only floating palette in a slot no other entry uses: there is nothing to plan
    ld a, [wDxFlags]
    bit DX_FLOAT_IN, a
    jr z, .plan
    inc hl
    ld a, [hl-]
    inc a
    jr nz, .plan
    ld a, 1
    call StatClearFor
    ld a, [hl]
    inc a
    call HeldSlot
    ld a, e
    cp 8
    jr nc, .moves
    pop hl
    ld a, [wFrameCount]
    ld hl, wDxFrame
    cp [hl]
    jr z, .held
    jr .drop

.moves:
    pop bc
    push bc
.plan:
    call Plan
    jr c, .late
    add sp, 2

    ; each marked entry to its palette's slot: b, d the fallbacks; c, e their slots
.retag:
    pop hl
    ld a, h
    or l
    jr z, .tagged
REPT 4
    inc hl
ENDR
    ld a, [hl]
    and 7
    cp b
    jr nz, .second
    ld a, [hl]
    and $F8
    or c
    ld [hl], a
    jr .retag

.second:
    cp d
    jr nz, .retag
    ld a, [hl]
    and $F8
    or e
    ld [hl], a
    jr .retag

.tagged:
    pop hl
    ret

.late:
    ; no time for a plan: a palette still in a slot no other entry uses is as good as last frame
    pop bc
    ld a, [wFrameCount]
    ld hl, wDxFrame
    cp [hl]
    jr nz, .drop                ; a VBlank rebuilt the OAM: the entries are others
    ld b, 0                     ; the fallback + 1 looked up last, and its slot in e ($FF: none)

.held:
    pop hl
    ld a, h
    or l
    jr z, .kept
REPT 4
    inc hl
ENDR
    call KeepSlot
    jr .held

.drop:
    pop hl
    ld a, h
    or l
    jr nz, .drop
.kept:
    pop hl
    ret

; hl -> a marked entry's attribute, b and e as HeldSlot left them (b = 0 at first), c = the slots in use: the entry to
; the slot that holds its palette, if one does. Keeps c, hl.
KeepSlot:
    ld a, [hl]
    and 7
    inc a
    cp b
    call nz, HeldSlot
    ld a, e
    cp 8
    ret nc
    ld a, [hl]
    and $F8
    or e
    ld [hl], a
    ret

; a = a fallback + 1, c = the slots in use. Out: b = it, e = the slot that holds its floating palette, $FF for none or
; one in use. Keeps c, hl.
HeldSlot:
    ld b, a
    ld de, wHolds
    di
    ld a, FLOAT_WRAM_BANK
    ldh [rSVBK], a

.find:
    ld a, [de]
    cp b
    jr z, .end
    inc e
    bit 3, e
    jr z, .find
.end:
    ld a, 1
    ldh [rSVBK], a
    ei
    bit 3, e
    jr nz, .none
    ld d, HIGH(AttrBit)
    ld a, [de]
    and c
    ret z
.none:
    ld e, $FF
    ret

; b = fallbacks of marked entries, c = slots the other entries use, hl -> floats. Decides each floating palette's slot
; and the palette writes (wWriteN) with interrupts on, so its working copy is on the stack. Out: carry if it is too late
; or a VBlank came meanwhile; else b, d the fallbacks and c, e their slots (the fallback itself for one without).
Plan:
    ldh a, [rLY]
    cp FLOAT_LATE
    jr c, .in_time
    cp LINES
    jr nc, .in_time
    scf
    ret

.in_time:
    ; a marked entry whose fallback has no floating palette is a fixed one
    push hl
    inc hl
    inc hl
    ld a, [hl]
    pop hl
    ld e, a
    cpl
    and b
    or c
    ld c, a
    ld a, e
    and b
    ld b, a
    ld a, e
    or c
    ld d, a                     ; d: slots taken (fixed entries, both fallbacks)
    ld a, [wFrameCount]
    push af                     ; to see whether a VBlank's logic ran meanwhile
    push hl                     ; the record
    add sp, -P_SIZE

    ; the slots' holdings, a byte at a time with interrupts off
    push bc
    push de
    ld hl, sp + 4 + P_HOLDS
    ld de, wHolds
.copy:                          ; two bytes a di region (the stack is in the banked WRAM)
REPT 4
    di
    ld a, FLOAT_WRAM_BANK
    ldh [rSVBK], a
    ld a, [de]
    ld b, a
    inc e
    ld a, [de]
    ld c, a
    inc e
    ld a, 1
    ldh [rSVBK], a
    ei
    ld a, b
    ld [hl+], a
    ld a, c
    ld [hl+], a
ENDR
    pop de
    pop bc
    ld hl, sp + P_WN
    ld [hl], 0
    ld hl, sp + P_SIZE
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld a, [hl+]
    push hl
    ld hl, sp + 2 + P_T1
    ld [hl], a                  ; no slot yet
    call Wants
    ld hl, sp + 2 + P_N1
    ld [hl], a
    pop hl
    ld a, [hl]
    ld hl, sp + P_T2
    ld [hl], a
    call Wants
    ld hl, sp + P_N2
    ld [hl], a

    ; a floating palette that a free slot still holds stays there
FOR S, 8
    ld hl, sp + P_HOLDS + S
    ld a, [hl]
    and a
    jr z, .kept\@
    bit S, d
    jr nz, .kept\@
    dec a
    ld e, a
    ld hl, sp + P_T1
    ld a, [hl]
    cp e
    jr nz, .second\@
    ld hl, sp + P_N1
    ld a, [hl]
    and a
    jr z, .kept\@
    ld hl, sp + P_T1
    ld [hl], S
    set S, d
    jr .kept\@
.second\@:
    ld hl, sp + P_T2
    ld a, [hl]
    cp e
    jr nz, .kept\@
    ld hl, sp + P_N2
    ld a, [hl]
    and a
    jr z, .kept\@
    ld hl, sp + P_T2
    ld [hl], S
    set S, d
.kept\@:
ENDR
    ; a slot holding a floating palette while its own entries come back gets its colors again
    ld e, 0
FOR S, 8
    ld hl, sp + P_HOLDS + S
    ld a, [hl]
    and a
    jr z, .own\@
    bit S, c
    jr z, .own\@
    ld hl, sp + P_WN
    ld a, S
    call AddWrite
.own\@:
ENDR
    ; one still without a slot takes the first free one in the order, while writes are left
    ld hl, sp + P_N1
    ld a, [hl]
    and a
    jr z, .first_done
    ld hl, sp + P_SIZE
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld b, [hl]                  ; the first fallback
    ld hl, sp + P_T1
    ld a, [hl]
    cp b
    jr nz, .first_done
    ld e, 1
    call NewSlot
    jr c, .first_done
    ld hl, sp + P_T1
    ld [hl], a
.first_done:
    ld hl, sp + P_N2
    ld a, [hl]
    and a
    jr z, .second_done
    ld hl, sp + P_SIZE
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    inc hl
    ld b, [hl]                  ; the second fallback
    ld hl, sp + P_T2
    ld a, [hl]
    cp b
    jr nz, .second_done
    ld e, 2
    call NewSlot
    jr c, .second_done
    ld hl, sp + P_T2
    ld [hl], a
.second_done:
    ; too late now, or a VBlank's logic ran meanwhile (the OAM is another): nothing is kept
    ld hl, sp + P_SIZE + 3          ; the pushed a
    ld a, [wFrameCount]
    cp [hl]
    jr nz, .late
    ldh a, [rLY]
    cp PLAN_END
    jr c, .commit
    cp LINES
    jr c, .late
.commit:
    ; the writes to WRAM bank 4 for Write, a byte at a time: the count and its pairs (Write reads
    ; no more than the count's)
    ld hl, sp + P_WN
    ld a, [hl]
    add a
    inc a
    ld b, a
    ld de, wWriteN

.out:
    ld a, [hl+]
    ld c, a
    di
    ld a, FLOAT_WRAM_BANK
    ldh [rSVBK], a
    ld a, c
    ld [de], a
    ld a, 1
    ldh [rSVBK], a
    ei
    inc e
    dec b
    jr nz, .out
    ld hl, sp + P_T1
    ld a, [hl+]
    ld c, a
    ld e, [hl]
    add sp, P_SIZE
    pop hl
    pop af
    ld a, [hl+]
    ld b, a
    ld d, [hl]
    dec hl
    and a                       ; carry clear
    ret

.late:
    add sp, P_SIZE
    pop hl
    pop af
    scf
    ret

; a = a fallback ($FF none), b = fallbacks of marked entries. Out: a non-zero if they want its
; palette. Keeps bc, de, hl.
Wants:
    cp 8
    jr nc, .no
    push hl
    ld h, HIGH(AttrBit)
    ld l, a
    ld a, [hl]
    pop hl
    and b
    ret

.no:
    xor a
    ret

; Plan's frame at sp + 2, d = slots taken, e = the palette (1 or 2). Takes the first free slot of
; the order and adds its write. Out: a = the slot and d with it, or carry (none free, or no write
; left). Keeps e.
NewSlot:
    ld hl, sp + 2 + P_WN
    ld a, [hl]
    cp MAX_WRITES
    ccf
    ret c
    ld hl, sp + 2 + P_SIZE
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld bc, FL_PREF
    add hl, bc

.try:
    ld a, [hl+]
    cp 8
    jr nc, .none                ; the order ends
    ld c, a
    ld b, HIGH(AttrBit)
    ld a, [bc]
    ld b, a
    and d
    jr nz, .try
    ld a, b
    or d
    ld d, a
    ld hl, sp + 2 + P_WN
    ld a, c
    call AddWrite
    ld a, c
    and a
    ret

.none:
    scf
    ret

; a = slot, e = its source (0 its own colors, 1 or 2 a floating palette), hl -> the frame's write
; count: one more palette write while there is room. Keeps a, bc, de.
AddWrite:
    push bc
    ld b, a
    ld a, [hl]
    cp MAX_WRITES
    jr nc, .full
    inc [hl]
    inc hl
    add a
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld [hl], b
    inc hl
    ld [hl], e
.full:
    ld a, b
    pop bc
    ret

; From the companions' pass: this frame's plan written at once.
WriteNow::
    call Record
REPT 4
    inc hl                      ; past the cell sprites and the rules
ENDR
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ; fall through

; hl -> floats: at FLOAT_LINE, the slots of wWriteN get their colors, one HBlank each.
Write:
    di
    ld a, FLOAT_WRAM_BANK
    ldh [rSVBK], a
    ld a, [wWriteN]
    ld b, a
    ld a, 1
    ldh [rSVBK], a
    ei
    inc b
    dec b
    ret z
    ld a, [wFrameCount]
    ld de, wDxFrame
    ld c, a
    ld a, [de]
    cp c
    ret nz                      ; a VBlank rebuilt the OAM: the idle hook redoes the plan

    ; the frame on screen draws its last sprites by then
.wait:
    ldh a, [rLY]
    cp FLOAT_LINE
    jr c, .wait
    cp LINES
    jr nc, .wait
    add b
    cp LINES
    ret nc                      ; an HBlank for each would run into the VBlank
    ld a, WRITE_LINES
    call StatClearFor
    di
    ld a, FLOAT_WRAM_BANK
    ldh [rSVBK], a
    ld de, wWrite

.write:
    push hl
    push bc
    ld a, [de]                  ; its slot
    ld c, a
    inc e
    ld a, [de]                  ; its source
    inc e
    and a
    jr nz, .floating
    ld b, a                     ; the slot holds its own colors again
    ld a, c
    add a
    add c
    add a
    add FL_OWN
    jr .colors

.floating:
    dec a
    ld a, FL_C1
    jr z, .first
    inc hl                      ; the second fallback
    ld a, FL_C2 - 1
.first:
    ld b, [hl]
    inc b                       ; the slot holds that fallback's palette
.colors:
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    push de
    ld a, c
    add LOW(wHolds)
    ld e, a
    ld d, HIGH(wHolds)
    ld a, b
    ld [de], a
    pop de
    ld a, c
    add a
    add a
    add a
    or $82                      ; the slot's color 1, auto-increment
    ld b, a
    ld c, LOW(rOCPD)
    WAIT_HBLANK
    ld a, b
    ldh [rOCPS], a
REPT 6
    ld a, [hl+]
    ldh [c], a
ENDR
    pop bc
    pop hl
    dec b
    jr nz, .write
    dec e
    ld a, [de]                  ; the last write's source: 0 if a slot only got its own colors back
    ld c, a
    ld a, 1
    ldh [rSVBK], a
    ei
    ld hl, wDxFlags
    res DX_FLOAT_IN, [hl]
    ld a, c
    and a
    ret z
    set DX_FLOAT_IN, [hl]
    ret

; de -> {db n; n x {dw map address (0: the record before's, read once); db tile; db Y, X, tile, attribute}}:
; a sprite after the game's for each cell showing its tile. n's bit 7: the OAM's last entries (a crowded line
; drops these, not companions); bit 6: a cell goes by the tile the queue writes there for the next VBlank.
Sprites:
    ld a, [de]
    inc de
    ld b, a
.each:
    ld a, [de]
    ld l, a
    inc de
    ld a, [de]
    ld h, a
    inc de
    or l
    jr z, .compare              ; c still holds that cell's tile
    ld a, h
    and $E0
    cp $80
    jr z, .read
    ld c, [hl]                  ; a game byte (floats.cell_sprite's watch) needs no HBlank
    jr .compare

.read:                          ; with interrupts on, to a line's HBlank or the VBlank
    ldh a, [rSTAT]
    and 2
    jr nz, .read
    di
    ldh a, [rSTAT]
    and 2
    jr z, .open
    ei                          ; an interrupt came between and the HBlank is gone: again
    jr .read

.open:
    ld c, [hl]                  ; VBK is 0 outside a di; VRAM stays open through the next mode 2
    ei
    bit 6, b
    call nz, QueuedTile
.compare:
    ld a, [de]
    inc de
    cp c
    jr nz, .skip
    ld a, [wFrameCount]
    ld hl, wDxFrame
    cp [hl]
    ret nz                      ; a VBlank rebuilt the OAM: the idle hook redoes the frame, sprites and all
    bit 7, b
    jr nz, .last
    call OamFree
    jr .placed

.last:
    call OamLast
.placed:
    jr c, .skip
    di                          ; a VBlank between the bytes would show the sprite in a wrong palette
REPT 4
    ld a, [de]
    inc de
    ld [hl+], a
ENDR
    ei
    jr .next

.skip:
    inc de
    inc de
    inc de
    inc de
.next:
    dec b
    ld a, b
    and $3F
    jr nz, .each
    ret

; hl = a map address, c = its tile. Out: c = the tile the queue's last entry starting at hl writes there,
; if one does. Or hl = a byte of a tile the game streams 32 bytes at a time (floats.look_sprite), c = that byte:
; then out what the entry for its 32 bytes writes there. Keeps b, de, hl.
QueuedTile:
    push de
    push hl
    push bc
    ld b, 0                     ; the byte's place in the entry's data
    ld a, h
    cp $98
    jr nc, .search
    ld a, l
    and 31
    ld b, a
    xor l
    ld l, a
.search:
    ld de, wQueue

.entry:
    ld a, [de]
    and a
    jr z, .done
    inc de
    cp h
    jr nz, .other
    ld a, [de]
    cp l
    jr nz, .other
    push de
    inc de
    inc de
    ld a, e
    add b
    ld e, a
    adc d
    sub e
    ld d, a
    ld a, [de]
    ld c, a
    pop de
.other:
    inc de
    ld a, [de]                  ; mode << 6 | count
    inc de
    cp $C0
    jr nc, .fill
    and $3F
    jr z, .page
    add e
    ld e, a
    adc d
    sub e
    ld d, a
    jr .entry

.page:
    inc d
    jr .entry
.fill:
    inc de
    jr .entry

.done:
    ld a, c
    pop bc
    ld c, a
    pop hl
    pop de
    ret

; Out: hl -> the shadow OAM's last free entry after the game's, or carry if there is none.
OamLast:
    ld hl, wShadowOam + OAM_END - 4
.find:
    ldh a, [hOamNext]
    cp l
    jr z, .check
    jr c, .check
    scf                         ; below it are the game's own entries
    ret

.check:
    ld a, [hl]
    and a
    ret z
    ld a, l
    sub 4
    ld l, a
    jr nc, .find
    ret

; Out: hl -> the shadow OAM's first free entry after the game's, or carry if there is none.
OamFree:
    ldh a, [hOamNext]
    ld l, a
    ld h, HIGH(wShadowOam)
.find:
    ld a, l
    cp OAM_END
    jr nc, .first
    ld a, [hl]
    and a
    ret z
    ld a, l
    add 4
    ld l, a
    jr .find

.first:
    ld l, 0                     ; among the game's: companion.asm clears a figure there when the OAM is full
.hole:
    ld a, [hl]
    and a
    ret z
    ld a, l
    add 4
    ld l, a
    cp OAM_HOLES
    jr c, .hole
    scf
    ret

; de -> {dw a game byte; db its least value for the rules to apply; db n; n x {dw map address; db its first tile; db
; cells; db attribute} (5 bytes); db BG slot; 8 bytes: its colors}. When the queue writes a rule's tile at its address,
; its cells get the attribute after their row has been drawn, and the slot its colors; at once if the map has it.
Rules:
    ld a, [de]
    ld l, a
    inc de
    ld a, [de]
    ld h, a
    inc de
    ld a, [de]
    inc de
    cp [hl]
    jr z, .go
    ret nc                      ; the game is not at that point
.go:
    ldh a, [rLY]
    cp RULES_LATE
    jr c, .in_time
    cp LINES
    ret c                       ; the walk would run into the VBlank: next frame
.in_time:
    ld a, [de]
    inc de
    ld b, a
    push de
    ld a, b
    add a
    add a
    add b                       ; 5 bytes a rule
    add e
    ld l, a
    adc d
    sub l
    ld h, a                     ; the palette after the rules
    ld c, b

.rule:
    pop de
    push de
    push bc
    push hl
    call Rule
    pop hl
    pop bc
    pop de
    ld a, e
    add 5
    ld e, a
    adc d
    sub e
    ld d, a
    push de
    dec c
    jr nz, .rule
    pop de
    ret

; de -> a rule, hl -> its palette
Rule:
    push hl
    ld a, [de]
    ld l, a
    inc de
    ld a, [de]
    ld h, a
    inc de
    ld a, [de]
    ld c, a                     ; its first tile
    inc de
    call InQueue
    jr c, .apply

    ; the map: the tile there, with another attribute?
    push de
    call StatClear
    di
    WAIT_HBLANK
    ld b, [hl]
    ld a, 1
    ldh [rVBK], a
    ld e, [hl]
    xor a
    ldh [rVBK], a
    ei
    ld a, b
    cp c
    ld a, e
    pop de
    jp nz, .done
    inc de
    ld c, a
    ld a, [de]
    dec de
    cp c
    jp z, .done
.apply:
    ; after the cells' row has been drawn in this frame (or the next, from the VBlank lines)
    ld a, l
    and $E0
    ld b, a
    ld a, h
    and 3
    or b
    swap a
    rrca                        ; the row
    inc a
    add a
    add a
    add a
    ld b, a                     ; its last line + 1

.wait_frame:
    ldh a, [rLY]
    cp LINES
    jr nc, .wait_frame
.wait_row:
    ldh a, [rLY]
    cp b
    jr c, .wait_row
    cp LINES - 2
    jr nc, .done                ; too near the VBlank: next frame heals it
    ld a, [de]
    ld b, a                     ; cells
    inc de
    ld a, [de]
    ld c, a                     ; attribute
    call StatClear
    di
    WAIT_HBLANK
    ld a, 1
    ldh [rVBK], a
    ld a, c

.cell:
    ld [hl+], a
    dec b
    jr nz, .cell
    xor a
    ldh [rVBK], a
    ei

    ; the slot's colors, half in each of two HBlanks
    pop hl
    push hl
    ld a, [hl+]
    add a
    add a
    add a
    or $80
    ld b, a
    ld c, LOW(rBCPD)
    call StatClear
    di
    WAIT_HBLANK
    ld a, b
    ldh [rBCPS], a
REPT 4
    ld a, [hl+]
    ldh [c], a
ENDR
    ei
    set 2, b                    ; past the first two colors: a STAT between the halves moves BCPS
    call StatClear
    di
    WAIT_HBLANK
    ld a, b
    ldh [rBCPS], a
REPT 4
    ld a, [hl+]
    ldh [c], a
ENDR
    ei

.done:
    pop hl
    ret

; hl = a map address, c = a tile. Out: carry if an entry of the queue the next VBlank flushes
; starts there with that tile. Keeps bc, de, hl.
InQueue:
    push de
    ld de, wQueue
.entry:
    ld a, [de]
    and a
    jr z, .no                   ; the end
    inc de
    cp h
    jr nz, .other
    ld a, [de]
    cp l
    jr nz, .other
    inc de
    inc de
    ld a, [de]
    cp c
    jr nz, .back
    pop de
    scf
    ret

.back:
    dec de
    dec de
.other:
    inc de
    ld a, [de]                  ; mode << 6 | count
    inc de
    cp $C0
    jr nc, .fill
    and $3F
    jr z, .page
    add e
    ld e, a
    adc d
    sub e
    ld d, a
    jr .entry

.page:
    inc d
    jr .entry
.fill:
    inc de
    jr .entry
.no:
    pop de
    and a
    ret

; Waits while a STAT is due within three lines, so that the di region after it cannot hold it
; back. Keeps bc, de, hl.
StatClear:
    ld a, 3
    ; fall through

; a = lines: waits while a STAT is due within them (counting on through the VBlank lines), so that a
; di region that long cannot hold it back. Keeps bc, de, hl.
StatClearFor::
    push bc
    ld c, a
.wait:
    ldh a, [rIE]
    and 2
    jr z, .done
    ldh a, [rLY]
    ld b, a
    ldh a, [rLYC]
    sub b
    jr nc, .ahead
    add LINES + 10              ; due after the VBlank lines
.ahead:
    dec a
    cp c
    jr c, .wait
.done:
    pop bc
    ret


; Below the float code, in the bank's free space (the overlay at $4000 ends near $4E60).
SECTION "float gauges", ROMX[$5E00], BANK[DX_OVERLAY_BANK]
INCLUDE "gauge_data.inc"

; Sprites for a state's gauges (floats.gauge: Oil Panic's spin, where the game draws no buckets). While the gate
; byte holds its value, the row the pick byte chooses shows two places, each the tile for its level byte's
; 5, 10 or 15 (none for 0).
Gauges:
    ld a, [wDxFlags]
    and 1 << DX_SETUP
    ret nz                      ; the tiles are not in yet
    ld a, [wFrameCount]
    ld hl, wDxFrame
    cp [hl]
    ret nz                      ; a VBlank rebuilt the OAM: the idle hook redoes the frame
    ld hl, GaugeStates
    ld a, [hl+]
    and a
    ret z
    ld b, a
    ld a, [wState]
    ld c, a

.state:
    ld a, [hl+]
    cp c
    jr z, .found
    inc hl
    inc hl
    dec b
    jr nz, .state
    ret

.found:
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [de]
    cp [hl]
    ret nz
    inc hl
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [de]
    and [hl]
    inc hl
    swap a                      ; a row is two places of 8 bytes
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    call .place

    ; the row's second place, then back
.place:                         ; hl -> db OAM y, x; dw level byte; db its three tiles, attribute
    ld a, [hl+]
    ld b, a
    ld a, [hl+]
    ld c, a
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [de]
    ld d, 0

.fifths:
    cp 5
    jr c, .level
    sub 5
    inc d
    jr .fifths

.level:
    ld a, d
    and a
    jr z, .none
    cp 4
    jr c, .tile
    ld a, 3
.tile:
    push hl
    dec a
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld e, [hl]
    pop hl
    inc hl
    inc hl
    inc hl
    ld d, [hl]
    inc hl
    push hl
    call OamFree
    jr c, .full
    ld a, b
    ld [hl+], a
    ld a, c
    ld [hl+], a
    ld a, e
    ld [hl+], a
    ld [hl], d

.full:
    pop hl
    ret
.none:
    ld de, 4
    add hl, de
    ret
