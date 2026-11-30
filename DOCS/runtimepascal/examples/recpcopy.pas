unit RecPCopy;
interface function Value: word;
implementation
type Cell = record
  tag: byte;
  data: word
end;
type CellRef = ^Cell;
var Sample: Cell = (1, $5678);

function Head: CellRef;
var Saved: CellRef;
begin
  Result := @Sample;
  Saved := Result;
  if Head = Saved then Exit(Saved);
  Exit(nil)
end;

function Value: word;
begin Exit(Head()^.data) end;
end.
