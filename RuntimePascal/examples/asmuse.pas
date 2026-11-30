unit AsmUse;
interface
function Value: byte;
implementation
function Value: byte;
begin
    Value := Native.Value() + 1
end;
end.
