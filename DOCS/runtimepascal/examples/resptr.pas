unit ResPtr;
interface
function Head: ^word;
implementation
var Cells: array[0..1] of word = (123, 456);
var Chosen: word;

function Head: ^word;
begin
  if Chosen = 0 then Result := @Cells[0] else Head := @Cells[1];
  Head := Result;
  Result := Head;
  Chosen := Result^;
  if Chosen = 123 then Exit(Result);
  if Chosen <> 456 then Exit(nil)
end;
end.
