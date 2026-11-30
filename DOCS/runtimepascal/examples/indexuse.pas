unit IndexUse;
interface
function Value: word;
implementation
function Value: word;
begin
  Exit(IndexLib.Value())
end;
end.
