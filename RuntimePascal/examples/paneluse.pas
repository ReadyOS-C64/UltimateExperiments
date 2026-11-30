unit PanelUse;
interface function Value: word;
implementation
var Pending: boolean;
external Panel.Pending;
var score: word;

function Value: word;
begin
  if Panel.Enabled then score := 16
  else score := 0;
  if Pending then score := score + 1;
  Pending := not Pending;
  Panel.Enabled := not Panel.Enabled;
  Value := score
end;
end.
