assembly unit OwnPoint;
interface
function Value: word;
function Clear: word;
function IsNil: byte;
implementation
var Number: word;
var Cell: byte;
var Handle: ^word = nil;
var Remote: reu word = $1133;
function Value: word;
    .call PtrSink.Put, #$12ff, #1, @Number
    .setptr Handle, @Number
    .loadref Handle
    clc
    adc #1
    .storeref Handle
    .loadvar Number
    .return
.endroutine
function Clear: word;
    .setptr Handle, nil
    .loadref Handle
    .return
.endroutine
function IsNil: byte;
    .call PtrSink.ReadOr, nil
    cmp #7
    bne Done
    .prepref nil
    .callprep PtrSink.ReadOr
Done:
    .return
.endroutine
end.
