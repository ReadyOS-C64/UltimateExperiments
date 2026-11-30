unit TypeDemo;
interface
type Count = integer;
     Flag = boolean;
var Total: Count;
function Advance(step: Count): Count;
function Active: Flag;
implementation
function Advance(step: Count): Count;
begin
  Total := Total + step;
  Advance := Total
end;
function Active: Flag;
begin
  Active := Total <> 0
end;
end.
