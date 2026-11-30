unit RecFrame;
interface function Value: word;
implementation
type Entry = record tag: byte; count: word end;
     Alias = Entry;
     Cursor = ^Alias;
var row: Entry = (1, 41);
    home: ^Entry;
function Value: word;
var first, second: Cursor = nil;
begin
    if first <> nil then Exit(0);
    first := @row;
    home := first;
    second := home;
    if first <> second then Exit(1);
    if second^.tag <> 1 then Exit(2);
    first^.count := 42;
    Exit(second^.count)
end;
end.
