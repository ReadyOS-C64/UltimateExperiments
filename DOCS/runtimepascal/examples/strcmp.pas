unit StrCmp;
interface function Value: word;
implementation
var item: string[12] = 'A''B';
var ceiling: string[8] = 'A''C';
var before: boolean;
var score: word;

function Value: word;
begin
  score := 0;
  before := (item < ceiling) and (item <> '');
  if before then score := 256;
  if 'A''B' = item then score := score + Length(item);
  if item >= ceiling then score := 4;
  item[3] := 'D';
  Value := score
end;
end.
