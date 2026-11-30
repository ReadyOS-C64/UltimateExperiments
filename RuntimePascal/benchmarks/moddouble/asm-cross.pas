assembly unit AsmCross;
interface
function Value: word;
implementation
uses AsmStep;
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
    .callprep AsmStep.Step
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
end.
