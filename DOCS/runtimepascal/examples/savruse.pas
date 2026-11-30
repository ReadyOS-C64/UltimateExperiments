unit SavrUse;
interface
function Value: word;
implementation

function Value: word;
begin
  Value := SaveRes.Value() + 1
end;
end.
