assembly unit Frames;
interface
function Mix(a,b,c: word): word;
function Last(a,b,c: word): word;
function Flag: boolean;
procedure Idle;
implementation
function Mix(a,b,c: word): word;
    .local Saved: word = $ffff
    .local ByteVal: byte = 7
    .local Zero: word
    pha
    .loadarg b
    .store Saved
    php
    plp
    pla
    .load Saved
    .return
.endroutine
function Last(i,j,k: word): word;
    tsx
    txs
    .depth 0
    .loadarg k
    .return
.endroutine
function Flag: boolean;
    .local On: boolean
    lda #$80
    .store On
    .load On
    .return
.endroutine
procedure Idle;
    .local WordVal: word = $ffff
    .return
.endroutine
end.
