; Shared definitions for Game & Watch Gallery DX.

DEF rVBK   EQU $FF4F
DEF rBCPS  EQU $FF68
DEF rBCPD  EQU $FF69
DEF rOCPS  EQU $FF6A
DEF rOCPD  EQU $FF6B
DEF rROMB  EQU $2100

; --- the original game ---
DEF Start           EQU $0150
DEF CallFar         EQU $0974   ; hl = address, a = bank; restores the bank it was called in
DEF StateInit       EQU $0247   ; runs the current state's own init through its table
DEF wState          EQU $C0A7   ; the current screen
DEF wStateChange    EQU $C0A6   ; set when a new state loads after this frame
DEF LoadTileSets    EQU $7799   ; in bank $0B: the state's tile records, part of the loader at $7766
DEF BANK_LOADER     EQU $0B

; --- ours ---
DEF DX_FIRST_BANK   EQU 16

; The first byte of a bank is its own number: the game's bank helpers read it from $4000 to
; switch back, and a VBlank that lands while this bank is mapped does the same.
DEF EngineApplyState EQU $4001
DEF EngineStampState EQU $4004
