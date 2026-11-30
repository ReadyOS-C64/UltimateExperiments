unit IdxCall;
interface function Value: word;
implementation

function Value: word;
begin
  Exit(TxtIndex.Value())
end;
end.
