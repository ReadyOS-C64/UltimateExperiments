unit ByteSeq;
interface
function Step(Expected: word): byte;
function Calls: word;
procedure Reset;
implementation
var Seen: word;
function Step(Expected: word): byte;
begin
    Seen := Seen + 1;
    if Seen <> Expected then Seen := 255;
    Exit(65)
end;
function Calls: word;
begin Exit(Seen) end;
procedure Reset;
begin Seen := 0 end;
end.
