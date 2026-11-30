unit MixCopy;
interface function Value: word;
implementation
type Entry = record
       tag: byte; count: word
     end;
     Alias = Entry;
var origin: Entry = (7, $1229);
    saved: Entry;
    pad: array[0..247] of byte;
    rows: array[5..6] of Alias;
    calls: word;
function Index: word;
begin calls := calls + 1; Exit(5) end;
function Value: word;
begin
  calls := 0;
  rows[Index()] := origin;
  saved := rows[Index()];
  Exit(saved.count + calls)
end;
end.
