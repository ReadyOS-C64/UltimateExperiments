unit Inspect;
interface
function Value: word;
function Read(Which: word): word;
implementation
type Reading = Session.Reading;
var Copy: Reading;
    Adjusted: word;

function Value: word;
begin
  Exit(Read(0))
end;

function Trial(Item: Reading): word;
begin
  Item.Total := Item.Total + 1;
  Exit(Item.Total)
end;

function Read(Which: word): word;
begin
  Copy := Session.Capture();
  if Which = 0 then Exit(Copy.Total);
  if Which = 1 then Exit(Copy.TagCode);
  Adjusted := Trial(Copy);
  if Adjusted = Copy.Total then Exit(0);
  Exit(Adjusted)
end;

end.
