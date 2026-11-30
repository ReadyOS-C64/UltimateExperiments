unit TypeUse;
interface function Value: word;
implementation
type Count = word;
const Step: Count = 2;
var n: Count;
function Value: Count;
begin
  n := TypeDemo.Advance(Step);
  if TypeDemo.Active() then n := n + 1;
  Value := n
end;
end.
