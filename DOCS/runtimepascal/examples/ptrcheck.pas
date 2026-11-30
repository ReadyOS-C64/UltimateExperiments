unit PtrCheck;
interface
function Value: word;
implementation
var target: word = $1234;
var p, q: ^word;

function Value: word;
begin
  if p = nil then p := @target;
  q := p;
  if (q = @target) and (nil <> p) then
    q^ := q^ + 1;
  Value := target
end;
end.
