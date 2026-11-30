unit MatchStr;
interface function Check(var item: string): word;
implementation
var padding: array[253] of byte;
var pivot: string[12] = 'ABCE';
var score: word;

function Check(var item: string): word;
begin
  score := 0;
  if item < pivot then score := 256;
  if pivot > item then score := score + 1;
  if item = pivot then score := 2;
  if 'Z' = item then score := 3;
  Check := score
end;
end.
