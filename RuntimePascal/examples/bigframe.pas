unit BigFrame;
interface function Value: word;
implementation

function Value: word;
var i: word = 50;
    values: array[1..50] of word;
begin
    if values[i] <> 0 then Exit(1);
    values[i] := $1234;
    Exit(values[1] + values[i])
end;
end.
