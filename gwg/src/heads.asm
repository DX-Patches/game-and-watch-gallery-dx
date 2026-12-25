; Fire's miss marks, in the data bank that holds its state (HEADS_BANK). With each miss the game's queue draws them all
; again: both rows empty, the heads that were there, the new one. MarkScan would write a cell's attribute each time,
; and at the third miss the frame's lines would run out before the new head has its colors.

DEF HEAD_CELLS EQU 2 * HEAD_COLUMNS
DEF NO_TILE    EQU $FF          ; no head has it

; In place of MarkScan, with its de and its carry: first the tile each cell ends up with, then the attributes of the
; cells that change.
HeadScan:
    ld a, [wState]
    cp HEADS_STATE
    jp nz, MarkScan
    push de
    add sp, -HEAD_CELLS
    ld hl, sp + 0
    ld b, l
    ld a, NO_TILE
REPT HEAD_CELLS
    ld [hl+], a
ENDR
    ld h, d
    ld l, e

.entry:
    ldh a, [rLY]
    cp LAST_LINE
    jr c, .in_time
    cp LINES
    jp c, .late
.in_time:
    ld a, [hl+]
    and a
    jr z, .drawn
    cp HIGH(HEADS)
    jr nz, .past
    ld a, [hl+]
    cp LOW(HEADS) + 32 + HEAD_COLUMNS
    jr nc, .skip
    ld e, a
    ld a, [hl+]                 ; mode << 6 | count
    dec a
    cp $3F
    jr nc, .general             ; not a copy across
    inc a
    ld c, a
    ld a, e
    and 31
    sub LOW(HEADS) & 31
    jr c, .left
    add c
    cp HEAD_COLUMNS + 1
    jr nc, .general
    ld a, e
    sub LOW(HEADS)
    jr c, .across               ; the row above
    cp HEAD_COLUMNS
    jr c, .first_row
    sub 32 - HEAD_COLUMNS
.first_row:
    add b
    ld e, a
    ld d, HIGH(wDxFlags)        ; the stack's page

.tile:
    ld a, [hl+]
    ld [de], a
    inc e
    dec c
    jr nz, .tile
    jr .entry

.left:
    add c
    jr nc, .across
    jr nz, .general             ; it reaches into the heads' columns
.across:
    ld a, c
.add:
    add l
    ld l, a
    jr nc, .entry
    inc h
    jr .entry

.past:
    inc hl
.skip:
    ld a, [hl+]
    cp $C0
    jr nc, .fill
    and $3F
    jr nz, .add
    inc h                       ; a count of 0 is 256
    jr .entry

.fill:
    inc hl
    jr .entry
.general:                       ; not one of those entries: nothing is changed yet
    add sp, HEAD_CELLS
    pop de
    jp MarkScan
.drawn:
    ld hl, sp + 0
    ld de, HEADS + wShadow - $9800

.cell:
    ld a, [hl+]
    ld c, a
    inc a
    jr z, .next                 ; NO_TILE
    di
    ld a, SHADOW_WRAM_BANK
    ldh [rSVBK], a
    ld a, [de]
    ld b, a
    ld a, 1
    ldh [rSVBK], a
    ei
    ld a, b
    cp c
    call nz, .changed
    jr c, .late
.next:
    inc e
    ld a, e
    cp LOW(HEADS) + HEAD_COLUMNS
    jr nz, .same_row
    ld e, LOW(HEADS) + 32
.same_row:
    cp LOW(HEADS) + 32 + HEAD_COLUMNS
    jr nz, .cell
    add sp, HEAD_CELLS
    pop de
    and a
    ret

.late:
    add sp, HEAD_CELLS
    pop de
    scf
    ret
; de = a cell in the shadow, c = its new tile. Out: carry if no time is left. Keeps de, hl.
.changed:
    push hl
    push de
    ld h, HIGH(HEADS)
    ld l, e
    ld a, c
    call ShadowSwap

    ; the cell's entry in the mark table: its rectangle is HEADS'
    ld a, e
    sub LOW(HEADS)
    cp HEAD_COLUMNS
    jr c, .top
    sub 32 - HEAD_COLUMNS
.top:
    add a
    add MARKS_CELLS
    ld hl, wDxMarks
    add [hl]
    ld e, a
    inc hl
    ld a, 0
    adc [hl]
    ld d, a
    ld a, [de]
    ld l, a
    inc de
    ld a, [de]
    ld h, a
    ld a, c
    call CellLookup
    pop de
    push de
    jr nc, .kept
    ld h, HIGH(HEADS)
    ld l, e
    ld d, a
    call AfterRows
    ld a, d
    call nc, PutAttr

.kept:
    pop de
    pop hl
    ret
