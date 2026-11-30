unit LocalUse;
interface function Value: word;
implementation
uses Locals;

function Value: word;
begin
  Exit(Score(4) + Locals.Value())
end;
end.
