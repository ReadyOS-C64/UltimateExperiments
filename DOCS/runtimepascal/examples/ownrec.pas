assembly unit OwnRec;
interface
function Value: word;
function Shade: byte;
implementation
type Entry = record
    Count: word;
    Color: byte
end;
var Padding: array[255] of byte;
var Item: Entry = ($34ff, 41);
var Handle: ^word;
function Value: word;
    .setptr Handle, @Item.Count
    .loadref Handle
    clc
    adc #1
    bcc Save
    inx
Save:
    .storeref Handle
    .loadref @Item.Count
    .return
.endroutine
function Shade: byte;
    .call PtrSink.ReadB, @Item.Color
    .return
.endroutine
end.
