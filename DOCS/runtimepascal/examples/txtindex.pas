unit TxtIndex;
interface function Value: word;
implementation
const Title = 'Don''t';
var Calls: word = 0;

function Pick: word;
begin
  Calls := Calls + 1;
  Exit(4)
end;

function Value: word;
begin
  Exit(Title[Pick()] + Calls * 256)
end;
end.
