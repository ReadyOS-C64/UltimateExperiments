unit PageInit;
interface function Value: word;
implementation
var pad: array[255] of byte;
var cells: array[128] of word
  = ($cafe, 0, $32);
var step: word = 1;

function Value: word;
begin
  cells[0] := cells[0] + step;
  Value := cells[0]
end;
end.
