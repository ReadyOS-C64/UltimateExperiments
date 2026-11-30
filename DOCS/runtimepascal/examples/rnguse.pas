unit RngUse;
interface
function Value: word;
implementation
uses CaseRng;

function Value: word;
begin
  Exit(CaseRng.Value() + 1)
end;
end.
