unit TextDemo;
interface function Value: word;
implementation
var title: string[12] = 'Don''t';
var ch: char;
var score: word;

function Value: word;
begin
  ch := title[1];
  score := Length(title);
  if ch = 'D' then score := score + 256;
  title[1] := 'W';
  Value := score
end;
end.
