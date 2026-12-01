.module ReuDemo
.export Main
.export Resume

Main:
    jsr AppReu.Init
    bcs Failed
    jsr ReuCode.Start
    jmp Save

Resume:
    jsr AppReu.Init
    bcs Failed
    jsr ReuCode.After
    jmp Save

Failed:
    ldx #1
Save:
    sta Result
    stx Result+1
    rts

Result:
    .word $ffff
