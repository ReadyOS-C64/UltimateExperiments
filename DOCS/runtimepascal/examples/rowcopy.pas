unit RowCopy;
interface function Value: word;
implementation
type Entry = record
       tag: byte; count: word
     end;
     Alias = Entry;
var pad: array[0..253] of byte;
    left: array[5..6] of Entry =
      ((3, 1), (4, 2));
    right: array[10..11] of Alias =
      ((7, $1229), (8, 9));
    order: word;
function Target: word;
begin order := order + 1; Exit(5) end;
function Origin: word;
begin order := order + order + 1;
      Exit(10) end;
function Value: word;
begin
  order := 0;
  left[Target()] := right[Origin()];
  if order <> 3 then Exit(0);
  if left[5].tag <> 7 then Exit(0);
  Exit(left[5].count + 1)
end;
end.
