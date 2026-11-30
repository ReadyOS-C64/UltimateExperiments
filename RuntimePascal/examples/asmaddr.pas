assembly unit Image;
interface
function Value: byte;
implementation
function Value: byte;
    jmp Work

Vector: .word Data+1
Span:   .byte Data-Vector

Work:
    lda #<Data+1
    cmp Vector
    bne Bad
    lda #>Data+1
    cmp Vector+1
    bne Bad
    ldx #2
    lda Data-1,x
    rts
Bad:
    lda #0
    rts
Data: .byte 7,42
.endroutine
end.
