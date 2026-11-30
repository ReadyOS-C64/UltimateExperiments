unit Flow;
interface
function Value: word;
implementation
var i: byte;
var total: reu word;
function Value: word;
begin
  i := 0;
  while i < 3 do
  begin
    if i = 1 then total := total + 10
    else total := total + 1;
    i := i + 1
  end;
  Value := total
end;
end.
