.module Demo
.export Main
.export Resume
.export Suspend

Main:
    jsr Helper.Mark
    jsr $ffd2
    rts

Resume:
    lda #$52
    jsr $ffd2
    rts

Suspend:
    rts

; The first module fills 40 KiB. The call reaches into RAM under BASIC ROM.
    .fill $9ff2, 0
