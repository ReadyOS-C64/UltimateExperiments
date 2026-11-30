assembly unit AsmLocal;
interface
function Value: word;
implementation
var remain: word;

function Value: word;
    lda #<$1388
    sta @remain
    lda #>$1388
    sta @remain+1
    lda #<$3039
    ldx #>$3039
Loop:
    .prepare
    .callprep Step
    ldy @remain
    bne Low
    dec @remain+1
Low:
    dec @remain
    bne Loop
    ldy @remain+1
    bne Loop
    .return
.endroutine

function Step(value: word): word;
    .loadarg value
    asl a
    tay
    txa
    rol a
    tax
    tya
    cpx #$3f
    bcc Done
    bne Reduce
    cmp #$fd
    bcc Done
Reduce:
    sec
    sbc #$fd
    tay
    txa
    sbc #$3f
    tax
    tya
Done:
    .return
.endroutine
end.
