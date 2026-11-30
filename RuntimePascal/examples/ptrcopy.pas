unit PtrCopy;
interface function Value: word;
implementation
type Entry = record tag: byte; count: word end;
     Alias = Entry;
var first: Entry = (7, $1229);
    pad: array[0..250] of byte;
    rows: array[5..5] of Alias;
    home: ^Entry;
function Value: word;
var frame: ^Alias;
begin
  frame := @first;
  home := @rows[5];
  home^ := frame^;
  frame^.count := 1;
  if home^.tag <> 7 then Exit(0);
  Exit(home^.count)
end;
end.
