; Game & Watch Gallery DX - companion sprites (gwg/companions.py makes the data): the colors a figure's own palettes
; lack, on sprites over it. Once a frame, first of the idle work: an entry of the shadow OAM that anchors one of the
; state's frames gets that frame's companions, in free entries after the game's.

INCLUDE "common.inc"
INCLUDE "attrs.inc"
INCLUDE "banks.inc"

DEF COMP_QUICK EQU 114          ; from this line on, no time to see which entries are off the screen
DEF COMP_SHORT EQU 133          ; from this line on, no time to look through the whole OAM
DEF COMP_FIRST EQU 134          ; from this line on, time for the figure among the first entries only (Fire's carriers)
DEF COMP_LATE  EQU 141          ; the writes, two lines at most, must end before the VBlank
DEF COMP_LAST  EQU 120          ; the LAST figures from this line on leave no time to plan the floating palettes
DEF COMP_ALONE EQU 130          ; and so do the ones of a pixel or two from this line on
DEF COMP_PLAN  EQU 120          ; after a plan for her, no time for the LAST figures from this line on, nor
DEF COMP_AFTER EQU 134          ; for the ones of a pixel or two from this one: its write is due in line 139
DEF COMP_KEEP  EQU 139          ; from this line on, no time for them to wait until Peach's pink is kept
DEF NO_PINK    EQU 4            ; beside CELLS_IN: there is none of hers
DEF PLANNED    EQU 8            ; beside both: her pink is to be written yet
DEF PEACH_ENTRY EQU 5           ; how many entries come after one of her dress's, in each of her poses
DEF COMP_CLEAR EQU 136          ; from this line on, no time to clear a figure
DEF COMP_HOLE  EQU 138          ; from this line on, no time to look for places among the game's entries
DEF POLE_TILE  EQU $4C          ; to 4F: the pole between Fire's carriers, an entry after theirs
DEF MISSES     EQU $C115        ; Fire's count of them
DEF LEFT_FREE  EQU 1            ; entries the companions leave free: Fire's corner icon needs one
DEF SEEN_X      EQU 167         ; an entry with X 1 to this shows on the screen
DEF LINE_SPRITES EQU 10         ; what the hardware draws on a line
DEF CROWD_TOP   EQU 96          ; OAM Y: a figure above it meets no line that full (Fire's carriers start lower)
DEF CROWD_LATE  EQU 128         ; from this line on, no time to count
DEF CROWD_LINES EQU 7           ; the most lines a LAST figure's companions show something on (companions.py)
DEF CROWD_SIZE  EQU CROWD_LINES + 8
DEF STACK_START EQU $DFEF       ; the game's, which stays in that page
DEF CROWD_ENTRY EQU 14          ; bytes the count takes for an entry
DEF COMP_LINES EQU 4            ; the writes' di region: no STAT may be due within these lines
; a shape's kind (companions.py):
;   bit 0 OVER   a pose the game draws for a frame over the one before it
;   bit 1 UNDER  one of those before it
;   bit 2 LAST   its companions come after the others', so that a full OAM or a line with more than ten sprites drops
;                them; without room for them the figure shows the game's tiles (Plain)
;   bit 3 MORE   after its companions comes a head with the ones of a pixel or two, which go behind the LAST figures'
;   bits 4-6     how many lines a LAST figure's companions color
;   bit 7 MOVED  the game's tiles have no such figure, so it never shows them
; After a LAST shape's companions: db the first of those lines, from the anchor's Y; db a bit for each entry of the
; figure whose pixels the second companion colors.

; Out: nz if Peach's dress is among the game's entries. (With fewer entries than that, at worst a plan for nobody.)
MACRO PEACH_THERE
    ldh a, [hOamNext]
    sub 4 * PEACH_ENTRY + 1
    ld l, a
    ld h, HIGH(wShadowOam)
    bit FLOAT_MARK, [hl]
ENDM

SECTION "companion", ROMX[$7000], BANK[DX_OVERLAY_BANK]  ; after float.asm (from $6000)

; From FrameOverlay (overlay.asm). Trashes every register.
Companions::
    xor a
    ld [wHole], a
    ld a, [wStateChange]
    and a
    ret nz
    ld a, [wState]
    cp 64
    ret nc
    add a
    add LOW(CompanionIndex)
    ld l, a
    adc HIGH(CompanionIndex)
    sub l
    ld h, a
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    or h
    ret z
    ld a, [hl+]
    ld d, a                     ; the anchor table's page: tile -> its first shape (0: none)
    ld b, [hl]                  ; how many of the state's frames an OAM holds at most
    ldh a, [rLY]
    cp LINES
    jr nc, .whole
    cp COMP_SHORT
    jp nc, .short
.whole:
    ; the game's last entry's tile: a later pose first, as it is drawn under the earlier
    ; (Fire's jump under its carriers, when the OAM has room for one set only)
    ldh a, [hOamNext]
    sub 2
    ret c                       ; no entries

.from:
    ld l, a
    xor a
    ld [wLastAnchor], a
    ld [wMore + 1], a
    ld a, l
    ld hl, 0                    ; the LAST figures wait on the stack, over this mark, until the others have theirs
    push hl
    ld h, HIGH(wShadowOam)
    ld l, a

.look:
    ldh a, [rLY]
    sub COMP_QUICK
    cp LINES - COMP_QUICK
    jr nc, .scan
.quick:
    ld e, [hl]
    ld a, [de]
    and a
    jp nz, .anchor
    ld a, l
    sub 4
    ld l, a
    jr nc, .quick
    jr .waiting

.after:                         ; past an anchor
    ld a, l
    sub 4
    ld l, a
    jr nc, .look
    jr .waiting

.scan:
    dec l
    ld a, [hl+]
    dec a
    cp SEEN_X
    jr nc, .hidden
    ld e, [hl]
    ld a, [de]
    and a
    jp nz, .anchor

.next:
    ld a, l
    sub 4
    ld l, a
    jr nc, .scan
.waiting:
    push de
    call CellSprites            ; float.asm: Fire's corner icon before the LAST figures' colors
    pop de
    ld e, CELLS_IN
    ld hl, sp + 1
    ld a, [hl]
    and a
    jr z, .each_last            ; none waits
    ld a, [wDxFlags]
    bit DX_FLOAT_IN, a
    jp z, .pink_first           ; no slot holds Peach's pink yet

.pink_seen:
    ldh a, [rLY]
    sub COMP_LAST
    cp LINES - COMP_LAST
    jr nc, .each_last
    push de
    call KeepNear               ; float.asm: they would leave no time for Peach's pink
    pop de
    ld e, CELLS_IN | NO_PINK
    jr z, .each_last
    ld e, CELLS_IN | PALETTES_IN
.each_last:
    pop hl
    ld a, h
    and a
    jr z, .more
    pop bc
    push de
    call Place
    pop de
    jr nc, .each_last

.forget:
    pop hl
    ld a, h
    and a
    jr z, .cells_in
    pop bc
    jr .forget

.more:
    ld hl, wMore
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld a, h
    and a
    jp nz, .last_ones           ; not a jr: the other states come by here, cycle for cycle as they always did
.cells_in:
    ld a, e
    ld [wHole], a
    ret

.hidden:
    ; off the screen to the side, where the hardware still counts it among a line's ten
    ld a, l
    ld [wHole], a
    dec l
    dec l
    xor a
    ld [hl+], a
    inc l
    jr .next

.short:
    ; from where the last frame's anchor was: a figure mostly keeps its place among the game's entries
    cp COMP_FIRST
    ld a, [wLastAnchor]
    jr c, .known
    ld a, [wMoreAnchor]
.known:
    ld c, a
    and 3
    cp 2
    jr nz, .unknown             ; never set
    ldh a, [hOamNext]
    dec a
    cp c
    jr c, .unknown              ; past the game's entries
    ld a, c
    jp .from

.unknown:
    ldh a, [rLY]
    cp COMP_LATE - 3            ; what a look through all of it takes
    ret nc
    jp .whole

; Peach's pink is planned before the companions that go last, or they would leave it no time, frame after frame
.pink_first:
    ldh a, [rLY]
    sub COMP_LAST
    cp LINES - COMP_LAST
    jr c, .no_plan
    PEACH_THERE
    ld e, CELLS_IN | NO_PINK
    jp z, .each_last
    push de
    call PinkFirst              ; float.asm
    pop de
    ld e, CELLS_IN
    jp nc, .pink_seen
    ld e, CELLS_IN | PALETTES_IN | PLANNED
    ldh a, [rLY]
    cp COMP_PLAN
    jp c, .each_last

.plain:
    pop hl
    ld a, h
    and a
    jr z, .few_too
    pop bc
    push de
    call Plain
    pop de
    jr .plain

.few_too:
    ldh a, [rLY]
    cp COMP_AFTER
    jp c, .more
    jr .done

.no_plan:
    ld e, CELLS_IN | PALETTES_IN ; there is nothing to keep either
    jp .each_last

.last_ones:
    ld a, [MISSES]
    ld b, a
    ld a, [wDxFlags]
    ld c, a
    rlca
    rlca
    and DX_MISSES >> 6
    cp b
    call nz, MissChange         ; float.asm
    ld a, e
    cp CELLS_IN
    jr nz, .few                 ; looked for already
    bit DX_FLOAT_IN, c
    jr z, .pink_alone
    ldh a, [rLY]
    sub COMP_ALONE
    cp COMP_KEEP - COMP_ALONE
    jr c, .keep_alone

.few:
    ld b, HIGH(wShadowOam)
    ld a, [wMoreAnchor]
    ld c, a
    push de
    call Place
    pop de
.done:
    ld a, e
    and ~PLANNED
    ld [wHole], a
    cp e
    ret z
    jp WriteNow                 ; float.asm: after the marks' work it could be too late, frame after frame

.pink_alone:
    ld e, CELLS_IN | PALETTES_IN
    ldh a, [rLY]
    sub COMP_LAST
    cp LINES - COMP_LAST
    jr c, .few
    push hl
    PEACH_THERE
    pop hl
    ld e, CELLS_IN | NO_PINK
    jr z, .few
    ld e, CELLS_IN
    push de
    push hl
    call PinkFirst
    pop hl
    pop de
    jr nc, .few
    ld e, CELLS_IN | PALETTES_IN | PLANNED
    jr .few_too

.keep_alone:
    push de
    push hl
    call KeepNear
    pop hl
    pop de
    jr z, .few
    ld e, CELLS_IN | PALETTES_IN
    jr .few

.anchor:
    push bc
    push de
    push hl
    call Match
    jr nc, .none
    pop bc
    ld a, [wLastAnchor]
    and a
    jr nz, .later
    ld a, c
    ld [wLastAnchor], a
.later:
    inc hl
    bit 2, [hl]                 ; LAST
    jr nz, .last
    ld a, [wMore + 1]
    and a
    jr nz, .noted
    ld a, c
    ld [wMoreAnchor], a
.noted:
    bit 3, [hl]                 ; MORE
    dec hl
    push bc
    call nz, KeepMore
    call Place
    jr c, .stop
    pop hl
    pop de
    pop bc

.placed:
    dec b
    jp nz, .after
    jp .waiting

.last:
    dec hl
    pop de
    pop af                      ; a = the figures still to find
    push bc
    push hl
    ld h, b
    ld l, c
    ld b, a
    jr .placed

.none:
    pop hl
    pop de
    pop bc
    jp .after

.stop:
    add sp, 6
.drop:
    pop hl
    ld a, h
    and a
    ret z
    pop bc
    jr .drop

; hl -> a shape's head with MORE, bc -> the anchor's tile: its second head noted for the end. Keeps bc, hl.
KeepMore:
    push hl
    ld a, [hl]
    inc a
    add a
    add a
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    ld a, l
    ld [wMore], a
    ld a, h
    ld [wMore + 1], a
    ld a, c
    ld [wMoreAnchor], a
    pop hl
    ret

; hl -> an entry's tile, a = the tile's first shape, d = the anchor table's page. Out: carry if the entry anchors one:
; hl -> its head {db companions, kind; the figure's first entry (bytes back from the tile), its entries}. Keeps d.
Match:
    ld e, a
    ld c, l
    dec l
    dec l
    ld a, [hl+]
    and a
    ret z                       ; a cleared entry
    inc l
    inc l
    ld a, [hl]                  ; its attribute
    and $E8
    ld b, a                     ; the entry's bank, flips and place behind the background or not

.shape:
    ld a, e
    dec a
    add a
    ld l, a
    ld h, d
    inc h                       ; the shapes' pointers follow the table
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld a, [hl+]                 ; the shape's
    cp b
    jr nz, .skip2
    ld a, [hl+]                 ; a second entry to check: its offset from this tile (0: none)
    and a
    jr z, .found
    add c
    push hl
    ld l, a
    ld h, HIGH(wShadowOam)
    ld a, [hl]
    pop hl
    cp [hl]
    jr z, .found
    jr .skip1

.skip2:
    inc hl
.skip1:
    inc hl
    ld e, [hl]                  ; the next shape on this tile
    inc e
    dec e
    jr nz, .shape
    and a
    ret

.found:
    inc hl
    inc hl
    scf
    ret

; hl -> a shape's head, bc -> the anchor's tile, d = the anchor table's page: its companions {db dy, dx, tile,
; attribute} in free entries, as many as fit. Out: carry if there is no time for any more.
Place:
    ; the first free entry, and the room from there
    ldh a, [hOamNext]
.free:
    ld e, a
    cp OAM_END
    jr nc, .full
    push hl
    ld h, HIGH(wShadowOam)
    ld l, a
    ld a, [hl]
    pop hl
    and a
    jr z, .room
    ld a, e
    add 4
    jr .free

.full:
    ld e, OAM_END
.room:
    call Room
    cp [hl]
    jr nc, .fits
    inc hl
    ld a, [hl-]
    bit 0, a                    ; OVER
    call nz, ClearUnder
    call Hole
    jr c, .fits
    call Room
    cp [hl]
    jr c, .some
.fits:
    ld a, [hl]
.some:                          ; a = how many have a place, e = the first one's
    ld d, a
    inc hl
    bit 2, [hl]                 ; LAST
    dec hl
    jr z, .count
    ldh a, [hOamNext]
    cp OAM_END
    jr z, .full_oam

.complete:
    ld a, d
    and a
    call nz, Crowded
    and a
    jp z, Plain
    ld d, a
    cp [hl]
    call nz, PlainRest
.count:                         ; d = how many
    ld a, d
    and a
    ret z                       ; none
    push de
    ld de, 4
    add hl, de
    ld d, b
    ld e, c
    dec e
    ld a, [de]
    ld c, a                     ; the anchor's X
    dec e
    ld a, [de]
    ld b, a                     ; and Y
    pop de
    ld a, COMP_LINES
    call StatClearFor           ; float.asm
    di
    push hl
    ld hl, wDxFrame             ; the frame the idle work is for: a VBlank before this pass rebuilt the OAM, and
    ld a, [wFrameCount]         ; the idle hook redoes the whole frame's work, so this pass must place none
    cp [hl]
    pop hl
    jr nz, .late
    ldh a, [rLY]
    cp COMP_LATE
    jr c, .in_time
    cp LINES
    jr c, .late                 ; this frame shows none
.in_time:
    push de
    ld a, d
    ld d, HIGH(wShadowOam)

.each:
    push af
    ld a, [hl+]
    add b
    ld [de], a
    inc e
    ld a, [hl+]
    add c
    ld [de], a
    inc e
REPT 2
    ld a, [hl+]
    ld [de], a
    inc e
ENDR
    pop af
    dec a
    jr nz, .each
    pop de
    ei
    and a
    ret

.late:
    ei
    scf
    ret

.full_oam:
    ; the game's list may have been cut off inside the figure: no companions for the entries it lacks
    push hl
    inc hl
    inc hl
    ld a, c
    sub [hl]                    ; its first entry
    inc hl
REPT 4
    add [hl]                    ; and past its last
ENDR
    pop hl
    cp OAM_END + 1
    jr c, .complete
    jr Plain

; e = the first free entry's place, OAM_END for none. Out: a = how many there are from there on, less LEFT_FREE.
Room:
    ld a, OAM_END - LEFT_FREE * 4
    sub e
    jr nc, .some
    xor a
.some:
    rrca
    rrca
    ret

; hl -> a shape's head: a run of free places for its companions, and LEFT_FREE more, among the game's entries, where
; the scan cleared those off the screen and ClearUnder a figure. Out: carry if there is one, e = its first place.
; Keeps bc, hl, and e if there is none.
Hole:
    ld a, [wHole]
    and a
    ret z
    ldh a, [rLY]
    cp LINES
    jr nc, .in_time
    cp COMP_HOLE
    ret nc
.in_time:
    push hl
    push bc
    ld a, [hl]
    add LEFT_FREE
    ld c, a
    ld a, [wHole]
    sub 2
    ld l, a
    ld h, HIGH(wShadowOam)

.look:
    ld b, c
.run:
    ld a, [hl]
    and a
    jr nz, .taken
    ld a, l
    add 4
    ld l, a
    dec b
    jr z, .found
    cp OAM_END
    jr c, .run
    jr .none

.taken:
    ld a, l
    add 4
    ld l, a
    cp OAM_END
    jr c, .look
.none:
    and a
    pop bc
    pop hl
    ret

.found:
    ld b, a
    ld a, c
    add a
    add a
    cpl
    inc a
    add b
    ld e, a
    scf
    pop bc
    pop hl
    ret

; hl -> a LAST shape's head, bc -> the anchor's tile: its second companion has no room, so the entries whose pixels it
; colors show the game's own tiles. Keeps bc, de, hl.
PlainRest:
    push hl
    push bc
    push de
    ld de, 4 + 4 * 2 + 1        ; past its two companions and their first line
    push hl
    add hl, de
    ld a, [hl]
    pop hl
    call PlainEntries
    pop de
    pop bc
    pop hl
    ret

; hl -> a shape's head, bc -> the anchor's tile: without room for its companions a figure shows the game's own tiles in
; its palette, whole, and not ours with holes. Entries in another palette than the anchor's stay. Out: no carry.
Plain:
    ld a, $FF
    ; fall through

; the same for the entries whose bit a has, the figure's first in bit 0
PlainEntries:
    push af
    inc hl
    ld a, [hl+]
    rla
    jr c, .moved
    ld a, [hl+]                 ; the figure's first entry, bytes back from the anchor's tile
    ld e, [hl]                  ; its entries
    sub c
    cpl
    add 1 + 3
    ld l, a
    ld h, b                     ; hl -> its attribute
    inc c
    ld a, [bc]
    and 7
    ld d, a
    pop bc                      ; b = their bits

.each:
    rrc b
    jr nc, .other
    ld a, [hl]
    and 7
    cp d
    jr nz, .other
    res 3, [hl]                 ; VRAM bank 0
.other:
REPT 4
    inc l
ENDR
    ld a, l
    cp OAM_END
    jr nc, .end                 ; the game's list was cut off inside the figure
    dec e
    jr nz, .each
.end:
    and a
    ret
.moved:
    pop af
    and a
    ret

; d = the anchor table's page. For a pose the game draws over the one before it for a frame, with no OAM entry left: the
; one before goes a frame early, and the pole with it, so that the new one has its companions. Keeps bc, hl, and e.
ClearUnder:
    push hl
    push bc
    push de
    ldh a, [rLY]
    cp COMP_CLEAR
    jr c, .in_time
    cp LINES
    jr c, .done
.in_time:
    ld hl, wShadowOam + 2

.scan:
    ld e, [hl]
    ld a, [de]
    and a
    jr z, .next
    push hl
    call Match
    jr nc, .not
    inc hl
    bit 1, [hl]                 ; UNDER
    jr nz, .found
.not:
    pop hl
.next:
    ld a, l
    add 4
    ld l, a
    cp OAM_END
    jr c, .scan
    jr .done

.found:
    inc hl
    ld a, [hl+]
    ld c, a
    ld b, [hl]
    pop hl
    ld a, l
    sub c
    ld l, a
    add 2
    ld [wHole], a
    ld c, 0

.clear:
    ld [hl], c
REPT 4
    inc l
ENDR
    dec b
    jr nz, .clear
    inc l
    inc l
    ld a, [hl-]
    dec l
    and ~3
    cp POLE_TILE
    jr nz, .done
    ld [hl], c
.done:
    pop de
    pop bc
    pop hl
    ret

; hl -> a LAST shape's head, bc -> the anchor's tile, e = the first free entry's place, a = how many companions have a
; place: how many of those, the largest first, show without an eleventh sprite on the lines they color, where the
; hardware would drop them and the scenery show through the figure. Out: a. Keeps bc, de, hl.
Crowded:
    push de
    push bc
    push hl
    ld d, a
    ld a, [hl+]
    add a
    add a
    add 3
    add l
    ld l, a
    adc h
    sub l
    ld h, a
    dec c
    dec c
    ld a, [bc]
    add [hl]                    ; the first line they color
    ld c, a
    cp CROWD_TOP
    jr c, .all
    ldh a, [rLY]
    cp LINES
    jr nc, .in_time
    cp CROWD_LATE
    jr c, .in_time

.all:
    ld a, d
.out:
    pop hl
    pop bc
    pop de
    ret

.in_time:
    ld a, [hl]                  ; that line from the anchor's
    ld h, d
    ld l, a
    push hl

    ; per first line, from 7 above it: how many entries start there
    ld a, c
    sub 7
    ld c, a
    ldh a, [hOamNext]
    dec a
    cp e
    ld a, e
    jr c, .counted
    ld a, OAM_END               ; the free places are among the game's entries: count to the last one
.counted:
    add sp, -CROWD_SIZE
    ld hl, sp + 0
    ld d, h
    ld b, l
    ld e, a
    xor a
REPT CROWD_SIZE
    ld [hl+], a
ENDR
    ; unrolled for a full OAM, as this is most of the count's time: past the entries there are fewer
    push de
    ld a, OAM_END
    sub e
    ld e, a
    ld d, 0
    ld h, d
    ld l, e
    add hl, hl
    add hl, de
    srl e
    add hl, de                  ; CROWD_ENTRY bytes for every 4 of them
    ld de, CrowdScan
    add hl, de
    pop de
    ld a, e
    ld de, .scanned
    push de
    push hl
    sub 4
    ld l, a
    ld h, HIGH(wShadowOam)
    ld d, HIGH(STACK_START)
    ret

.scanned:
    ; the figure's companions that have a place
    ld hl, sp + CROWD_SIZE
    ld a, b
    add 7
    sub [hl]
    ld b, a
    inc hl
    ld c, [hl]
    inc hl
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    push hl
REPT 4
    inc hl
ENDR
    push bc

.companion:
    ld a, [hl+]
    inc hl
    inc hl
    inc hl
    add b
    ld e, a                     ; the last one's bucket is kept in e
    ld a, [de]
    inc a
    ld [de], a
    dec c
    jr nz, .companion
    pop bc
    pop hl
    inc hl
    ld a, [hl]
    swap a
    and 7
    ld b, a                     ; b = the lines, c = how many are in

.test:
    push bc
    push de

    ; a line's sprites are those that start there or up to 7 above it
    ld hl, sp + 4
    ld d, h
    ld e, l
    xor a
REPT 8
    add [hl]
    inc hl
ENDR
.line:
    cp LINE_SPRITES + 1
    jr nc, .crowded
    add [hl]
    inc hl
    ld c, a
    ld a, [de]
    inc de
    cpl
    inc a
    add c
    dec b
    jr nz, .line
    pop de
    pop bc

.done:
    ld a, c
    add sp, CROWD_SIZE + 2
    jp .out

.crowded:
    ; without the last one, then
    pop de
    pop bc
    ld a, [de]
    dec a
    ld [de], a
    dec c
    jr z, .done
    jr .test

; Crowded's count, from its .scanned: hl -> an entry's Y, b = the buckets' low byte on the stack's page d, c = the first
; bucket's line.
SECTION "crowd scan", ROMX[$4C00], BANK[DX_OVERLAY_BANK]  ; between the overlay (it ends near $4400) and the racks
CrowdScan:
FOR I, OAM_END / 4
    ld a, [hl-]
    sub c
    cp CROWD_LINES + 7
    jr nc, .far\@
    add b
    ld e, a
    ld a, [de]
    inc a
    ld [de], a
.far\@:
    dec l
    dec l
    dec l
ENDR
ASSERT @ - CrowdScan == CROWD_ENTRY * OAM_END / 4
    ret

INCLUDE "companion_data.inc"    ; last: it opens sections of its own
