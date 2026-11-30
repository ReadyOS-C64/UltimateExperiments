unit Seeded;
interface function Value: word;
implementation
const Count = 3;
var counts: array[Count] of word
  = ($cafe, 5 * 4);
var cell: word = 1;

function Value: word;
begin
  counts[cell] := counts[cell] + 1;
  Value := counts[cell]
end;
end.
