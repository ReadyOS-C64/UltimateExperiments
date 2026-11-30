unit JoinDemo;
interface function Value: word;
implementation
var title: string[12] = 'GO';
var joined: string[12];
var suffix: string[3] = '!';
var score: word;

function Value: word;
begin
  joined := (title + suffix) + '';
  title := title + 'W';
  score := Length(joined);
  if joined = 'GO!' then score := score + 256;
  Value := score
end;
end.
