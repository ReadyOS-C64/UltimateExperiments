unit Records;
interface
function Read: word;
implementation
type Point = record
  x, y: word;
  shade: byte
end;
     Marker = Point;
var left, right: Marker;
var selected: word;
function Read: word;
begin
  left.x := left.x + 256;
  left.shade := 3;
  right.x := left.x + 16;
  if left.shade = 3 then selected := right.x else selected := 0;
  Read := selected
end;
end.
