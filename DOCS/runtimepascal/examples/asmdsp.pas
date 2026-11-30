assembly unit Dispatch;
interface function Value: byte;
implementation
function Missing: byte; external Away.Value;
procedure Omitted;
    .call Missing
.endroutine
function Value: byte;
    jmp (First)
First: .word &Route
.endroutine
function Route: byte;
    jmp (Second)
Second: .word &Result
.endroutine
function Result: byte;
    lda #42
    rts
.endroutine
end.
