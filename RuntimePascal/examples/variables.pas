unit Vars;
interface
function Value: word;
implementation
var
  count: word;
  total: reu word;
function Value: word;
begin
  count := count + 256;
  total := total + count;
  Value := total
end;
end.
