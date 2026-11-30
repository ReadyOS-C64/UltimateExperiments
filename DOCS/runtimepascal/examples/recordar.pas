unit RecordAr;
interface function Value: word;
implementation
type Entry = record
  count: word;
  tag: byte
end;
type Table = array[5..6] of Entry;
var pad: array[255] of byte;
var rows: Table;
var row: byte = 5;

function Value: word;
begin
  rows[row].count := rows[row].count + 1;
  rows[row].tag := 1;
  rows[row + rows[row].tag].count := $1234;
  Value := rows[row].count + rows[6].count
end;

end.
