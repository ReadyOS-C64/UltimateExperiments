unit PtrNest;
interface
function Value: word;
implementation
var valueAt: word = 512;

function Add(amount: word): word;
var p: ^word;
begin
  p := @valueAt;
  p^ := p^ + amount;
  Exit(p^)
end;

function Value: word;
var p: ^word;
begin
  p := @valueAt;
  if p^ = 512 then Exit(Add(3) + p^);
  Exit(p^)
end;
end.
