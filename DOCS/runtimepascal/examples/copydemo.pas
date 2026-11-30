unit CopyDemo;
interface function Value: word;
implementation
var note: string[8] = 'R''E';
var saved: string[8];
var score: word;

function Value: word;
begin
  saved := note;
  score := Length(saved);
  if saved[1] = 'R' then
    score := score + 256;
  note := 'OK';
  Value := score
end;
end.
