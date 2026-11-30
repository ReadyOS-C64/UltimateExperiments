unit RecRow;
interface function Value: word;
implementation
type Entry = record tag: byte; count: word end;
var rows: array[5..6] of Entry = ((1, $1111), (2, $2222));
    home: ^Entry;
    position: word;
function Value: word;
begin
    position := 6;
    home := @rows[position];
    position := 5;
    if home = @rows[position] then Exit(0);
    home^.tag := home^.tag + 1;
    if home^.tag < 3 then Exit(1);
    Exit(home^.count)
end;
end.
