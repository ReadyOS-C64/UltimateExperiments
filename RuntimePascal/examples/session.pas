unit Session;
interface
function Value: word;
implementation

function Value: word;
begin
  Exit(ViewGrid.Value() + AsmUse.Value())
end;

end.
