unit ResPtr;
interface
function Head: ^word;
implementation
var Cells: array[0..1] of word = (123, 456);
var Chosen: word;

procedure Put(p: ^word); external PtrTake.Put;
function Head: ^word;
begin
  Result := @Cells[0];
  Put(Result);
  Exit(Result)
end;
end.
