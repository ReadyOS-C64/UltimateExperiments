unit PtrRow;
interface function Value: word;
implementation
type Entry = record
  count: word;
  shade: byte
end;
var pad: array[255] of byte;
var rows: array[5..6] of Entry = (($1234), ($0100));
var row: byte;
var p: ^word;
var q: ^byte;

function Value: word;
begin
  if p = nil then
  begin
    row := 5;
    p := @rows[row].count;
    q := @rows[row].shade;
    row := 6
  end;
  p^ := p^ + 1;
  q^ := 7;
  Value := rows[5].count + rows[row].count
end;

end.
