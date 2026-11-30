unit ResPtr;
interface
function Head: ^word;
implementation
var Cells: array[0..1] of word = (123, 456);
procedure Bump(var item: word);
begin item := item + 1 end;

function Head: ^word;
begin
  Result := @Cells[0];
  if Result = nil then Exit(nil);
  if Result^ = 123 then Result[0] := 200;
  Bump(Result^);
  Exit(Head)
end;
end.
