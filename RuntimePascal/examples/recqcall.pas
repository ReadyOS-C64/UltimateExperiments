unit RecQCall;
interface
function Value: word;
implementation
function Value: word;
begin
  if nil = RecQTwin.Head() then Exit($0123);
  if RecOps.Head() = RecQTwin.Head() then Exit($0456);
  if RecOps.Head() = RecOps.Head() then Exit($D173);
  Exit(0)
end;
end.
