unit Preset;
interface
function Value: word;
procedure Restore;
implementation
const SavedTot = $20FF;
      SavedTag = $0449;

function Value: word;
begin
  Exit(SavedTot)
end;

procedure Restore;
begin
  Session.Remember(SavedTot, SavedTag)
end;

end.
