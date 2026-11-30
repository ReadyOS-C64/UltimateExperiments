unit RecPtr;
interface function Value: word;
implementation
type Entry = record lead: byte; count: word; tail: byte end;
     EAlias = Entry;
     EPtr = ^EAlias;
var pad: array[0..253] of byte;
    item: Entry;
    home: EPtr;
    copy: ^Entry;
function Value: word;
begin
    if home = nil then begin home := @item; item.count := $1234 end;
    copy := home;
    if copy <> @item then Exit(0);
    copy^.count := copy^.count + 1;
    Exit(copy^.count)
end;
end.
