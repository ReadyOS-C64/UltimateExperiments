unit PtrTake;
interface
procedure Put(p: ^word);
function SawNil: byte;
implementation
var Seen: byte;
procedure Put(p: ^word);
begin
  if p = nil then Seen := 1 else begin Seen := 0; p^ := 88 end
end;
function SawNil: byte;
begin Exit(Seen) end;
end.
