assembly unit AsmStep;
interface
function Step(value: word): word;
implementation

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
