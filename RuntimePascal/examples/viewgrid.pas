unit ViewGrid;
interface
function Value: word;
procedure Change;
implementation
uses Grid;
function Value: word;
begin
    if Home = nil then Exit(0);
    Exit(RowRead.Deref(Home) +
        RowRead.Second(Grid.Cells))
end;
procedure Change;
begin
    Grid.Cells[129] := $0003
end;
end.
