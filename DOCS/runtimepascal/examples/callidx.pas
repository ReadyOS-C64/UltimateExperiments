unit CallIdx;
interface
function Value: word;
implementation

procedure Bump(var N: word);
begin
    N := N + 1
end;

function Value: word;
begin
    Grid.Home()[1] := $2468;
    Bump(Grid.Home()[1]);
    if Grid.Home()[1] = $2469 then Exit(Grid.Home()[1] + 1);
    Exit(0)
end;
end.
