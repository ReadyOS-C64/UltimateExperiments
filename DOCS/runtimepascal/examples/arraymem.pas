unit ArrayMem;
interface
function Value: word;
implementation
uses Array;
var previous: word;
function Value: word;
begin
  previous := ReadW($7F00, 127);
  Value := WriteW($7F00, 127, previous + 1)
end;
end.
