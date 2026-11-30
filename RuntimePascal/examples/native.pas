assembly unit Native;
interface
function Value: byte;
implementation
function Value: byte;
    lda #$29
    clc
    adc #1
.endroutine
end.
