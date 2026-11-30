unit SendMail;
interface
function Value: word;
implementation
var padding: array[255] of byte;
var item: string[8] = 'ABCDE';
var score: word;

function Value: word;
begin
  score := Mailbox.Swap(0, item);
  item := 'X';
  score := score + Mailbox.Swap(1, item);
  if item[5] = 'E' then
    score := score + 256;
  Value := score
end;
end.
