unit ResPUse;
interface
function Value: word;
implementation

function Value: word;
begin
  Value := ResPtr.Head()[0]
end;
end.
