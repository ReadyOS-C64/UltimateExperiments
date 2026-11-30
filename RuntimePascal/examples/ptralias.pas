unit PtrAlias;
interface
type Count = integer;
     CountPtr = ^Count;
function Value: word;
implementation
type Link = CountPtr;
var target: Count = $1234;
var first, other: Link = nil;

function Value: word;
begin
  if first = nil then first := @target;
  other := first;
  other^ := other^ + 1;
  Value := first^
end;

end.
