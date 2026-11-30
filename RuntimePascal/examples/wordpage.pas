unit WordPage;
interface function Value: word;
implementation
var pad: array[255] of byte;
var cells: array[128] of word;

function Value: word;
begin
  cells[0] := cells[0] + 257;
  Value := cells[0]
end;
end.
