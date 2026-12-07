unit Session;
interface
function Value: word;
procedure Remember(Total, TagCode: word);
function Recall(Which: word): word;
implementation
type Reading = record
  Total, TagCode: word
end;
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

end.
