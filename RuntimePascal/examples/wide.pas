unit Wide;
interface
function Value: word;
function Sum(a: word; b: word): word;
function Tail: word;
implementation
var n: word;
function Value: word;
begin
  Value := Sum(256, 2) + Tail()
end;
function Sum(a: word; b: word): word;
begin
  if a > b then
    n := a + b + a + b + a + b;
  Sum := n
end;
function Tail: word;
begin
  Tail := 16
end;
end.
