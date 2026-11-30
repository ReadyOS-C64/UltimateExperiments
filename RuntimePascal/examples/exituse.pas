unit ExitUse;
interface function Value: word;
implementation
uses Exits;
var score: word;

function Value: word;
begin
  Touch(0);
  Touch(3);
  score := 0;
  if Ready(2) then score := $0080;
  if Ready(3) then score := score + $1000;
  Exit(score + Count() + Exits.Value())
end;
end.
