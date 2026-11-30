unit Indexed;
interface function Value: word;
implementation
const First = 300;
var counts: array[First..First + 2] of word;
var cell: word = First;

function Value: word;
begin
  counts[cell] := counts[cell] + 1;
  Value := counts[cell]
end;
end.
