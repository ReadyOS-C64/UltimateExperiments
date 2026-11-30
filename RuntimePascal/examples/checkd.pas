unit CheckD;
interface
function Value: byte;
implementation
function Value: byte;
begin
  Value := D.Value() + D.Value()
end;
end.
