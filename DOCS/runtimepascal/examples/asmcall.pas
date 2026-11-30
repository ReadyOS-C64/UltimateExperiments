assembly unit Bridge;
interface
function Value: word;
function Echo(a, b: word): word;
implementation
uses Math;
function Sum(a, b: word): word; external Math.Add;
function Value: word;
    .local Saved: word = $fedc
    ; A forward-defined routine receives a local word and an immediate.
    .call Forward, Saved, #$0110
    .return
.endroutine
function Echo(a, b: word): word;
    .loadarg a
    .prepare
    .loadarg b
    .prepare
    .callprep Add
    .call Math.Idle
    .loadarg a
    .prepare
    lda #1
    .prepbyte
    .callprep Forward
    .return
.endroutine
function Forward(a, b: word): word;
    .call Sum, a, b
    .return
.endroutine
end.
