unit ArrMath;
interface
function Bump(step: word;
  var items: array of word): word;
implementation
function Bump(step: word;
  var items: array of word): word;
begin
  items[0] := items[0] + step;
  Bump := items[0]
end;
end.
