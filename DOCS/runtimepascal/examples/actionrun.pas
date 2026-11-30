unit ActRun;
interface
function Value: word;
implementation
uses Actions;
procedure Add(amount: word); external Actions.Add;
function Value: word;
begin
  Add(255 + 1);
  Value := Read()
end;
end.
