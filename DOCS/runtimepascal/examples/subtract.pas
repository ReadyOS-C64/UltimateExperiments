unit Subtract;
interface
function Value: word;
implementation
var n: word;
function Value: word;
begin
  n := 257;
  n := n - 1;
  Value := 512 - (n + 1)
end;
end.
