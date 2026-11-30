unit RecCall;
interface
function Value: word;
implementation
function Value: word;
begin
  Value := Records.Read() + 1
end;
end.
