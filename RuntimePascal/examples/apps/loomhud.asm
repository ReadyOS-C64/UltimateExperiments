; STAR LOOM -- draw two decimal counters in the bitmap.
.module LoomHud
.export Draw

Draw:
    tsx
    lda $0106,x
    sta Lo
    lda $0105,x
    sta Hi
    ldy #50
    jsr Decimal
    tsx
    lda $0104,x
    sta Lo
    lda $0103,x
    sta Hi
    ldy #66
    jsr Decimal

    ; Read C64 character ROM and copy glyphs into VIC RAM.
    php
    sei
    lda $01
    pha
    and #$fb
    sta $01
    lda #0
    sta $fb
    lda #$a0
    sta $fc
    ldx #0
Glyph:
    lda Message,x
    and #$3f
    asl a
    asl a
    asl a
    sta $fd
    lda #$d0
    adc #0
    sta $fe
    ldy #7
Pixels:
    lda ($fd),y
    sta ($fb),y
    dey
    bpl Pixels
    clc
    lda $fb
    adc #8
    sta $fb
    lda $fc
    adc #0
    sta $fc
    inx
    cpx #120
    bne Glyph
    pla
    sta $01
    plp
    rts

Decimal:
    ldx #0
Place:
    lda #48
    sta Digit
Take:
    lda Lo
    sec
    sbc TensLo,x
    pha
    lda Hi
    sbc TensHi,x
    bcc Emit
    sta Hi
    pla
    sta Lo
    inc Digit
    bne Take
Emit:
    pla
    lda Digit
    sta Message,y
    iny
    inx
    cpx #5
    bne Place
    rts

Lo: .byte 0
Hi: .byte 0
Digit: .byte 0
TensLo: .byte $10,$e8,$64,$0a,$01
TensHi: .byte $27,$03,$00,$00,$00
Message:
    ; STAR LOOM
    .byte 32,32,83,84,65,82,32,76,79,79
    .byte 77,32,32,32,32,32,32,32,32,32
    .byte 32,32,32,32,32,32,32,32,32,32
    .byte 32,32,32,32,32,32,32,32,32,32
    ; SUSPEND 00000    RESUME 00000
    .byte 32,32,83,85,83,80,69,78,68,32
    .byte 48,48,48,48,48,32,32,32,32,82
    .byte 69,83,85,77,69,32,48,48,48,48
    .byte 48,32,32,32,32,32,32,32,32,32
    ; CTRL-B  READYOS
    .byte 32,32,67,84,82,76,45,66,32,32
    .byte 82,69,65,68,89,79,83,32,32,32
    .byte 32,32,32,32,32,32,32,32,32,32
    .byte 32,32,32,32,32,32,32,32,32,32
