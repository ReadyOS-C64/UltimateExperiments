assembly unit AsmNear;
interface
function Value: word;
implementation
var Count: word = $1234;
var Flag: byte = $80;

function Value: word;
    lda #$80
    bit @Flag
    beq Read
    dec @Count+1
Read:
    ldy #1
    lda @Count
    ldx @Count, y
    .return
.endroutine
end.
