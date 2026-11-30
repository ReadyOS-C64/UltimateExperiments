unit PtrArg;
interface
function Value: word;
implementation

type WordPtr = ^word;
var n: word;
var p: WordPtr;

function Value: word;
begin
  p := @n;
  PtrRelay.Pass(256, p);
  Value := n + 1
end;
end.
