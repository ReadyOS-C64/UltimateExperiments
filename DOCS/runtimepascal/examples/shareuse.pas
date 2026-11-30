unit ShareUse;
interface
function Value: word;
implementation
function Value: word;
begin
  Shared.Count := Shared.Count + 256;
  Value := Shared.Count
end;
end.
