unit RecEq;
interface
type Cell = RecOps.Cell;
type CellRef = ^Cell;
function Compare(left, right: CellRef): word;
function Check(p: CellRef): word;
implementation
function Compare(left, right: CellRef): word;
begin
  if left = right then Exit($CAFE);
  if left <> right then Exit($4100);
  Exit(0)
end;
function Check(p: CellRef): word;
begin
  if p = nil then Exit($1001);
  if nil <> p then Exit($1002);
  Exit(0)
end;
end.
