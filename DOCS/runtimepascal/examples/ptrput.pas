unit PtrPut;
interface
function Value: word;
implementation
var counter: word = $1234;
var p, q: ^word;
var started: byte;

function Value: word;
begin
  if started = 0 then
  begin
    p := @counter;
    q := p;
    started := 1
  end;
  q^ := p^ + $0102;
  Value := counter
end;
end.
