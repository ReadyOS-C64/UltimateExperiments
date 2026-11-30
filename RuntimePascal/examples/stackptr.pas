assembly unit StackPtr;
interface
function Value: word;
procedure Fault;
function Read: word;
implementation
var Cells: array[2] of word = ($3456, $1122);
var Handle: ^word = nil;

function Value: word;
    .local Pos: word = 1
    .local Ref: ^word = nil
    .setptr Ref, @Cells[Pos]
    .call PtrSink.Put, #$12ff, #1, Ref
    .setptr Handle, @Cells[#0]
    .loadref Ref
    .return
.endroutine

procedure Fault;
    .setptr Handle, @Cells[#2]
    .return
.endroutine

function Read: word;
    .loadref Handle
    .return
.endroutine

end.
