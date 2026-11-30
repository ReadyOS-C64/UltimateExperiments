unit FrmCopy;
interface function Value: word;
implementation
type Entry = record tag: byte; count: word end;
     Alias = Entry;
var pad: array[0..253] of byte;
    rows: array[5..5] of Entry;
function Value: word;
var prior: word = 1;
    tmp: Alias = (7, $1229);
begin
  rows[5] := tmp;
  tmp.count := 1;
  if rows[5].tag <> 7 then Exit(0);
  Exit(rows[5].count + prior)
end;
end.
