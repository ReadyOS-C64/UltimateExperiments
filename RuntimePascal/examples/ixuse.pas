unit IxUse;
interface
function Value: word;
implementation
function Value: word;
begin
    Exit(AsmIndex.Value())
end;
end.
