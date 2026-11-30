unit TrimUse;
interface function Value: word;
implementation
function Value: word;
begin
    Value := TrimInit.Value() + TrimInit.Pub + TrimInit.FarV()
end;
end.
