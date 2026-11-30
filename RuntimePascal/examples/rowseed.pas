unit RowSeed;
interface function Value: word;
implementation
const Start: word = $1200 + $34;
type Entry = record
  count: word;
  tag: byte;
  spare: byte
end;
type Table = array[5..7] of Entry;

var pad: array[255] of byte;
var left, right: Table = ((Start, 'A'), (), ($0200));

function Value: word;
begin
  left[5].count := left[5].count + 1;
  Value := left[5].count + right[5].count
           + left[6].count + right[7].count
end;

end.
