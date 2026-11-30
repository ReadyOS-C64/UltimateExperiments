unit Caller;
interface
function Value: word;
implementation
function Value: word;
begin
  Value := Bridge.Value() + 1
end;
end.
