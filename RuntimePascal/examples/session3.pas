unit Session;
interface
type Reading = record
  Total, TagCode: word
end;
function Value: word;
procedure Remember(Total, TagCode: word);
function Recall(Which: word): word;
function Capture: Reading;
implementation
var Draft, Archive: Reading;

function Value: word;
begin
  Exit(ViewGrid.Value() + AsmUse.Value())
end;

procedure Remember(Total, TagCode: word);
begin
  Draft.Total := Total;
  Draft.TagCode := TagCode;
  Archive := Draft;
  Draft.Total := 0
end;

function Recall(Which: word): word;
begin
  if Which = 0 then Exit(Archive.Total);
  Exit(Archive.TagCode)
end;

function Capture: Reading;
begin
  Exit(Archive)
end;

end.
