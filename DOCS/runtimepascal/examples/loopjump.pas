unit LoopJump;
interface
function Value: word;
implementation
var n, t: word;
function Value: word;
begin
  n := 0;
  t := 0;
  while n < 5 do
  begin
    n := n + 1;
    if n = 1 then continue;
    repeat
      t := t + 1;
      if t = 1 then continue;
      break
    until t >= 20;
    if n = 3 then break
  end;
  Value := t * 10 + n
end;
end.
