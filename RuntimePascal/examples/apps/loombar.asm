; STAR LOOM -- display and raster IRQ.
.module LoomBar
.export Clear
.export Dot
.export Error
.export Show
.export BarsOff
.export WaitKey

Clear:
    lda #147
    jmp $ffd2
Dot:
    lda #46
    jsr $ffd2
    lda #32
    jmp $ffd2
Error:
    jsr Clear
    ldx #0
ErrLoop:
    lda ErrText,x
    beq ErrDone
    jsr $ffd2
    inx
    bne ErrLoop
ErrDone:
    jmp WaitKey
ErrText:
    ; REU ERROR - CTRL-B
    .byte 82,69,85,32,69,82,82,79,82,32
    .byte 45,32,67,84,82,76,45,66,0

WaitKey:
    jsr $ffe4
    cmp #2
    bne WaitKey
    ; ReadyOS calls Suspend here. BASIC returns to this routine.
    jsr $10f0
    jmp BarsOff

Show:
    ; The two bitmap colours are light blue and black.
    ldx #0
    lda #$e0
Colors:
    sta $8400,x
    sta $8500,x
    sta $8600,x
    sta $8700,x
    inx
    bne Colors

    php
    sei
    lda $dd02
    sta OldDir
    ora #3
    sta $dd02
    lda $dd00
    sta OldBank
    and #$fc
    ora #1
    sta $dd00
    lda $d018
    sta OldAdr
    lda #$18
    sta $d018
    lda $d016
    sta OldH
    and #$ef
    sta $d016
    lda $d011
    and #$7f
    sta OldV
    ora #$20
    sta $d011
    lda $d020
    sta OldB
    lda $d021
    sta OldBg
    lda #0
    sta $d020
    sta $d021

    lda $0314
    sta OldIRQ
    lda $0315
    sta OldIRQ+1
    lda #<Raster
    sta $0314
    lda #>Raster
    sta $0315
    lda #0
    sta Phase
    lda RasterY
    sta $d012
    lda $d01a
    sta OldMask
    ora #1
    sta $d01a
    lda #1
    sta $d019
    sta Active
    plp
    rts

Raster:
    lda $d019
    and #1
    beq OtherIRQ
    lda #1
    sta $d019
    ldx Phase
    lda BarColor,x
    sta $d020
    inx
    txa
    and #7
    tax
    stx Phase
    lda RasterY,x
    sta $d012
    jmp $ea81
OtherIRQ:
    jmp (OldIRQ)

BarsOff:
    lda Active
    beq OffDone
    php
    sei
    lda OldMask
    sta $d01a
    lda #1
    sta $d019
    lda OldIRQ
    sta $0314
    lda OldIRQ+1
    sta $0315
    lda OldBank
    sta $dd00
    lda OldDir
    sta $dd02
    lda OldAdr
    sta $d018
    lda OldH
    sta $d016
    lda OldV
    sta $d011
    lda OldB
    sta $d020
    lda OldBg
    sta $d021
    lda #0
    sta Active
    plp
OffDone:
    rts

; The same top and bottom stripes fit PAL and NTSC.
RasterY:  .byte 28,33,38,43,50,251,255,4
BarColor: .byte 6,14,3,14,0,14,6,0
Phase:   .byte 0
Active:  .byte 0
OldIRQ:  .word 0
OldMask: .byte 0
OldDir:  .byte 0
OldBank: .byte 0
OldAdr:  .byte 0
OldH:    .byte 0
OldV:    .byte 0
OldB:    .byte 0
OldBg:   .byte 0
