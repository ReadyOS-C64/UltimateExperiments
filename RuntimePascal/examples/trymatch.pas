unit TryMatch;
interface function Value: word;
implementation
var padding: array[255] of byte;
var item: string[8] = 'ABCD';
var score: word;

function Value: word;
begin
  score := MatchStr.Check(item);
  item[4] := 'E';
  Value := score
end;
end.
