unit RecQTwin;
interface
type Cell = RecOps.Cell;
type CellRef = ^Cell;
function Head: CellRef;
implementation
function Head: CellRef;
begin Exit(nil) end;
end.
