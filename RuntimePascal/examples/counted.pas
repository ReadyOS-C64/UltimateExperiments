unit Counted;
interface
function Value: word;
implementation
var i, total, stopAt: word;
function Value: word;
begin
  total := 0;
  stopAt := 4;
  for i := 1 to stopAt do begin
    total := total + i;
    stopAt := 1
  end;
  for i := 2 downto 0 do total := total + i;
  Value := total
end;
end.
