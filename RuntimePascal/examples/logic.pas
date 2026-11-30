unit Logic;
interface
function Value: word;
implementation
var hits, n: word;
function Touch: word;
begin
  hits := hits + 1;
  Touch := hits
end;
function Value: word;
begin
  hits := 0;
  n := 0;
  if 1 = 1 or Touch() = 1 then n := 7;
  if n = 0 and Touch() = 1 then n := 9;
  if not (n = 7 and Touch() = 1) then n := 99;
  Value := n * 10 + hits
end;
end.
