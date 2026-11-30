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

procedure Bump(var n: word);
begin n := n + 1 end;

function Head: CellRef;
begin
  Result := @Sample;
  Result^.data := $1200;
  Bump(Head^.data);
  Exit(Result)
end;
end.
