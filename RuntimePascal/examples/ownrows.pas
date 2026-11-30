assembly unit OwnRows;
interface
function Value: word;
procedure Fault;
function Read: word;
implementation
type Entry = record
    Count: word;
    Shade: byte
end;
var Padding: array[255] of byte;
var Rows: array[2] of Entry = (($1234, 41), ($0100, 43));
var Handle: ^word;

function Value: word;
    .local Index: word = 1
    .setptr Handle, @Rows[Index].Count
    .call PtrSink.Put, #$22ff, #1, @Rows[#0].Count
    .loadref @Rows[#0].Count
    .return
.endroutine

procedure Fault;
    .setptr Handle, @Rows[#2].Count
    .return
.endroutine

function Read: word;
    .loadref Handle
    .return
.endroutine
end.
