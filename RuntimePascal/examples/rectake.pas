unit RecTake;
interface
type Cell = RecOps.Cell;
type CellRef = ^Cell;
procedure Touch(p: CellRef);
implementation
procedure Touch(p: CellRef);
begin p^.data := $6543 end;
end.
