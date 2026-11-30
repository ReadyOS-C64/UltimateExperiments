unit RecAsgn;
interface function Value: word;
implementation
type Entry = record
       tag: byte; count: word
     end;
     Alias = Entry;
function Value: word;
var target: Alias = (3, 1);
    origin: Entry = (7, $0229);
begin
  if origin.tag = 7 then
    target := origin
  else Exit(0);
  origin.count := 1;
  if target.tag <> 7 then Exit(0);
  target := target;
  Exit(target.count + 1)
end;
end.
