; STAR LOOM -- 320 by 200, two colours.
; One 8-line strip fits in a 320-byte buffer.
; Four logical samples form one hi-res byte.
.module LoomArt
.export Strip
.export Fetch

; Pascal word argument: strip number, 0..24.
Strip:
    tsx
    lda $0104,x
    sta Band
    asl a
    asl a
    asl a
    sta Scan

NextLine:
    jsr Bounds
    lda Scan
    and #7
    clc
    adc #<Buffer
    sta $fb
    lda #>Buffer
    adc #0
    sta $fc
    ldx #0

Cell:
    lda #4
    sta Bits
    lda #0
    sta Packed
Sample:
    jsr Pixel
    asl Packed
    asl Packed
    ora Packed
    sta Packed
    inx
    dec Bits
    bne Sample
    ldy #0
    sta ($fb),y
    clc
    lda $fb
    adc #8
    sta $fb
    lda $fc
    adc #0
    sta $fc
    cpx #160
    bne Cell
    inc Scan
    lda Scan
    and #7
    bne NextLine

    ; REU destination = strip * $0140.
    ldx #1
    lda Band
    lsr a
    lsr a
    clc
    adc Band
    sta AppReu.Offset,x
    lda Band
    asl a
    asl a
    asl a
    asl a
    asl a
    asl a
    sta AppReu.Offset
    lda #<Buffer
    sta AppReu.Addr
    lda #>Buffer
    sta AppReu.Addr,x
    lda #$40
    sta AppReu.Length
    lda #1
    sta AppReu.Length,x
    lda #0
    jsr AppReu.Stash
    jmp Result

; Bring the cached image straight into VIC RAM.
Fetch:
    ldx #1
    lda #0
    sta AppReu.Addr
    sta AppReu.Offset
    sta AppReu.Offset,x
    lda #$a0
    sta AppReu.Addr,x
    lda #$40
    sta AppReu.Length
    lda #$1f
    sta AppReu.Length,x
    lda #0
    jsr AppReu.Fetch
Result:
    ldx #0
    bcc BDone
    inx
    rts

Bounds:
    lda Scan
    sec
    sbc #92
    bcs Rad
    eor #$ff
    adc #1
Rad:
    tay
    lda #80
    sta Low
    sta High
    sta Shade
    cpy #49
    bcs BDone
    lda Sphere,y
    clc
    adc #80
    sta High
    lda #80
    sec
    sbc Sphere,y
    sta Low
    lda Sphere,y
    lsr a
    clc
    adc #73
    sta Shade
BDone:
    rts

Pixel:
    lda Scan
    cmp #26
    bcc Blank
    cmp #154
    bcc Orbit
    jmp Ground
Orbit:
    txa
    sec
    sbc #80
    bcs RingAbs
    eor #$ff
    adc #1
RingAbs:
    lsr a
    lsr a
    cmp #17
    bcs Planet
    tay
    txa
    lsr a
    lsr a
    clc
    adc #76
    sta Tilt
    lda Scan
    sec
    sbc Tilt
    bcs RingTest
    ; The far half of the ring goes behind the sphere.
    eor #$ff
    adc #1
    cpx Low
    bcc RingTest
    cpx High
    bcc Planet
RingTest:
    cmp Rings,y
    beq Solid
    clc
    adc #2
    cmp Rings,y
    beq Solid
    adc #1
    cmp Rings,y
    beq Weave

Planet:
    cpx High
    bcs StarPix
    cpx Low
    bcc StarPix
    beq Solid
    cpx Shade
    bcs DarkSide
    txa
    lsr a
    lsr a
    adc Scan
    adc #3
    and #7
    cmp #4
    bcc Solid
    bcs Weave
DarkSide:
    txa
    eor Scan
    and #7
    beq Weave
Blank:
    lda #0
    rts
Solid:
    lda #3
    rts
Weave:
    txa
    adc Scan
    and #1
    clc
    adc #1
    rts

StarPix:
    txa
    eor Scan
    and #$1f
    bne Blank
    txa
    lsr a
    adc Scan
    and #7
    bne Blank
    lda #2
    rts

Ground:
    ; Recurring hills above a receding lattice.
    txa
    and #31
    cmp #16
    bcc Hill
    eor #31
Hill:
    lsr a
    lsr a
    clc
    adc #163
    cmp Scan
    beq Solid
    bcs StarPix
    lda Scan
    cmp #173
    beq Weave
    cmp #181
    beq Weave
    cmp #193
    beq Weave
    lsr a
    lsr a
    sta Tilt
    txa
    eor Tilt
    and #15
    bne Blank
    jmp Weave

; Ellipse half-widths by distance from the centre line.
Sphere:
    .byte 37,37,37,37,37,37,37,37,36,36
    .byte 36,36,36,36,35,35,35,35,34,34
    .byte 34,33,33,32,32,32,31,31,30,29
    .byte 29,28,27,26,25,25,24,23,22,21
    .byte 20,19,17,16,15,13,11,8,0
Rings:
    .byte 22,22,22,22,22,21,21,20,20
    .byte 19,18,17,15,13,11,8,4
Band:   .byte 0
Scan:   .byte 0
Bits:   .byte 0
Packed: .byte 0
Tilt:   .byte 0
Low:    .byte 0
High:   .byte 0
Shade:  .byte 0
Buffer: .fill 320,0
