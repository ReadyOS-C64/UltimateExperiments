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

function Head: CellRef;
begin
  Result := @Sample;
  if nil = Result then Exit(nil);
  if Head <> Result then Exit(nil);
  Exit(Head)
end;
end.
