unit RecOps;
interface
type Cell = record
  tag: byte;
  data: word
end;
type CellRef = ^Cell;
function Head: CellRef;
implementation
var Sample: Cell = (1, $4321);

procedure Touch(p: CellRef); external RecTake.Touch;
function Head: CellRef;
begin
  Result := @Sample;
  Touch(Head);
  Exit(Head)
end;
end.
