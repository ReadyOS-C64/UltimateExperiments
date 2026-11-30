unit PtrRead;
interface
function Value: word;
implementation
var target: word = $1234;
var p, q: ^word = nil;
var started: byte;

function Value: word;
begin
  if started = 0 then
  begin
    p := @target;
    q := p;
    started := 1
  end;
  target := target + 1;
  Value := q^
end;
end.
