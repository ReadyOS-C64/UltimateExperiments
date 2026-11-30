assembly unit DataTab;
interface function Value: byte;
implementation
function Offline: byte; external Away.Value;
data Unused;
    .word &Discard
.enddata
procedure Discard;
    .call Offline
    .return
.endroutine
data Vectors;
    .word &Answer
.enddata
function Answer: byte;
    lda #42
    rts
.endroutine
function Value: byte;
    .byte $6c
    .word &Vectors
.endroutine
end.
