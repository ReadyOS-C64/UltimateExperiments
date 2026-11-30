unit PtrArray;
interface function Value: word;
implementation
var padding: array[255] of byte;
var cells: array[4..6] of word = ($1234, $5678, $9abc);
var first: word = 4;
var p: ^word = nil;

function Value: word;
begin
  if p = nil then p := @cells[first];
  p^ := p^ + 1;
  Value := p^
end;
end.
