unit UsePre;
interface
function Value: word;
procedure Apply;
implementation

function Value: word;
begin
  Exit(Preset.Value())
end;

procedure Apply;
begin
  Preset.Restore
end;

end.
