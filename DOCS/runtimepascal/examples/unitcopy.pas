unit UnitCopy;
interface function Value: word;
implementation
type Entry = record
       tag: byte; count: word
     end;
     Alias = Entry;
var small: Entry = (1, 1);
    pad: array[0..250] of byte;
    target: Alias = (3, 1);
    origin: Entry = (7, $1229);
function Value: word;
begin
  target := origin;
  origin.count := 1;
  small := target;
  small := small;
  if small.tag <> 7 then Exit(0);
  Exit(small.count + 1)
end;
end.
