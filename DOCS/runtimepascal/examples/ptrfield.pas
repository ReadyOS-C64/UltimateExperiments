unit PtrField;
interface
function Read: word;
implementation
type Point = record
  x: word;
  shade: byte
end;
var padding: array[255] of byte;
var item: Point;
var p: ^word;
var shade: ^byte;
function Read: word;
begin
  p := @item.x;
  p^ := p^ + 256;
  shade := @item.shade;
  shade^ := 7;
  Read := item.x
end;
end.
