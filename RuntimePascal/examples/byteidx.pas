unit ByteIdx;
interface function Value: word;
implementation
var cells: array[255..256] of word
  = (10, 20);
var cell: byte = 255;

function Value: word;
begin
  cells[cell + 1] := cells[cell + 1] + 1;
  Value := cells[cell] + cells[cell + 1]
end;
end.
