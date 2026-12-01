; Moving raster stripes, restricted to the top VIC border.
.module LoomBar
.export BarsOn
.export BarsOff

.macro Copy 2
    lda \1
    sta \2
.endmacro

.macro Vector 2
    .mcall Copy, \1, \2
    .mcall Copy, \1+1, \2+1
.endmacro

.macro Palette 1
    .assert \1
    .repeat \1
        .byte 14,3
    .endrep
    .byte 0
.endmacro

BarsOn:
    php
    sei
    .mcall Vector, $0314, OldIRQ
    .mcall Copy, $d01a, OldMask
    .mcall Copy, $d020, OldColor
    .mcall Copy, #<Raster, $0314
    .mcall Copy, #>Raster, $0315
    lda #0
    sta Frame
    sta $d020
    lda #20
    sta Due
    sta $d012
    lda #1
    sta $d019
    ora OldMask
    sta $d01a
    plp
    rts

Raster:
    lda $d019
    and #1
    beq OtherIRQ
    sta $d019
    ; Finish the whole stripe before allowing a KERNAL IRQ.
    ; If the IRQ arrived late, skip this frame.
    bit $d011
    bmi Next
    lda Due
    clc
    adc #1
    cmp $d012
    bcc Next
    ldx #0
Stripe:
    lda Colors,x
    sta $d020
    inx
    cpx #5
    beq Next
    lda Due
    clc
    adc #3
    sta Due
WaitLine:
    cmp $d012
    bne WaitLine
    beq Stripe
Next:
    ; Move the five transitions between VIC lines 20 and 47.
    inc Frame
    lda Frame
    and #31
    cmp #16
    bcc Forward
    eor #31
Forward:
    clc
    adc #20
    sta Due
    sta $d012
    jmp $ea81
OtherIRQ:
    jmp (OldIRQ)

BarsOff:
    php
    sei
    .mcall Copy, OldMask, $d01a
    lda #1
    sta $d019
    .mcall Vector, OldIRQ, $0314
    .mcall Copy, OldColor, $d020
    plp
    rts

Colors:
    .mcall Palette, 2
Frame:    .byte 0
Due:      .byte 0
OldMask:  .byte 0
OldColor: .byte 0
OldIRQ:   .word 0

; ABI shims for Pascal's CPU bus, KERNAL and bulk REU calls.
.export Peek
.export Poke
.export PutChar
.export GetKey
.export Glyph
.export MoveReu
.export Leave
Peek:
    tsx
    lda $0104,x
    sta $fb
    lda $0103,x
    sta $fc
    ldy #0
    lda ($fb),y
    ldx #0
    rts
Poke:
    tsx
    lda $0106,x
    sta $fb
    lda $0105,x
    sta $fc
    lda $0104,x
    ldy #0
    sta ($fb),y
    rts
PutChar:
    tsx
    lda $0104,x
    jmp $ffd2
GetKey:
    jmp $ffe4
Leave:
    jmp $10f0

; Copy one ROM glyph. Pascal positions and formats the counters.
Glyph:
    tsx
    lda $0104,x
    sta $fb
    lda $0103,x
    sta $fc
    lda $0106,x
    asl a
    asl a
    asl a
    sta $fd
    lda #$d0
    adc #0
    sta $fe
    php
    sei
    lda $01
    pha
    and #$fb
    sta $01
    ldy #7
GlyphRow:
    lda ($fd),y
    sta ($fb),y
    dey
    bpl GlyphRow
    pla
    sta $01
    plp
    rts

; Bit 15 of the length selects fetch. Slot zero is app-owned.
MoveReu:
    tsx
    ldy #1
    lda $0108,x
    sta AppReu.Addr
    lda $0107,x
    sta AppReu.Addr,y
    lda $0106,x
    sta AppReu.Offset
    lda $0105,x
    sta AppReu.Offset,y
    lda $0104,x
    sta AppReu.Length
    lda $0103,x
    and #$7f
    sta AppReu.Length,y
    lda #0
    ldy $0103,x
    bmi Fetch
    jsr AppReu.Stash
    jmp Status
Fetch:
    jsr AppReu.Fetch
Status:
    ldx #0
    bcc Good
    inx
Good:
    rts
