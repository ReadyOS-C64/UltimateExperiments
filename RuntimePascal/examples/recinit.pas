unit RecInit;
interface function Value: word;
implementation

const Start: word = $1200 + $34;
type Entry = record
  tag: byte;
  count: word;
  spare: byte
end;
var pad: array[254] of byte;
var a, b: Entry = ('A', Start);
var extra: record count: word; tag: byte end = ($0100, 3);

function Value: word;
begin
  a.count := a.count + 1;
  Value := a.count + b.count + extra.count
end;

end.
