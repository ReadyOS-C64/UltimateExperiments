unit RecOpUse;
interface function Value: word;
implementation
type Cell = RecOps.Cell;
type CellRef = ^Cell;
function Head: CellRef; external RecOps.Head;

function Value: word;
begin Exit(Head()^.data) end;
end.
