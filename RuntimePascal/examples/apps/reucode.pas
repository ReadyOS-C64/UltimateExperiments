unit ReuCode;
interface
function Start: word;
function After: word;
implementation
function Acquire(Slot: word): word; external AppReu.Acquire;
function Drop(Slot: word): word; external AppReu.Drop;
function GetByte(Slot, Offset: word): word; external AppReu.GetByte;
function PutByte(Slot, Offset, Value: word): word; external AppReu.PutByte;

function Start: word;
var Status: word;
begin
    Status := Acquire(0);
    if Status > $ff then Exit(Status);
    Status := PutByte(0, $fedc, $2a);
    if Status <> 0 then Exit(Status);
    Start := GetByte(0, $fedc)
end;

function After: word;
var Status: word;
begin
    Status := GetByte(0, $fedc);
    if Status <> $2a then Exit(Status);
    Status := Drop(0);
    if Status <> 0 then Exit(Status);
    After := GetByte(0, $fedc)
end;
end.
