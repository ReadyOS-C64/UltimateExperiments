assembly unit MacLib;
interface function Value: byte;
implementation
function Value: byte;
    .mlib sample.mac
    lda #6
    .mcall AddMany, #9, 4
    rts
.endroutine
end.
