unit LocRec;
interface function Value: word;
implementation
type Item = record tag: byte; count: word end;
     Alias = Item;
var first: Item = (2, 99);

function Value: word;
var first, second: Alias = (7, $0028);
    delta: word = 1;
    extra: record data: word end = (2);
begin
    if first.tag <> 7 then Exit(0);
    first.count := first.count + delta;
    second.count := second.count + extra.data;
    if first.count = second.count then Exit(1);
    Exit(second.count)
end;
end.
