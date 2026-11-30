unit RecQUse;
interface
function Value: word;
implementation
type Cell = RecOps.Cell;
type CellRef = ^Cell;
function Head: CellRef; external RecOps.Head;
function Compare(left, right: CellRef): word; external RecEq.Compare;
function Value: word;
begin Exit(Compare(Head(), Head())) end;
end.
