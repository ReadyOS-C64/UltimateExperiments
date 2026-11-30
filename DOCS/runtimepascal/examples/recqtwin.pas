unit RecQTwin;
interface
type Cell = RecOps.Cell;
type CellRef = ^Cell;
function Head: CellRef;
implementation
var Sample: Cell = (1, $4321);
function Head: CellRef;
begin Exit(@Sample) end;
end.
