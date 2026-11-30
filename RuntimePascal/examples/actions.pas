unit Actions;
interface
procedure Add(n: word);
function Read: word;
implementation
var total: reu word;
procedure Add(amount: word);
begin
  total := total + amount
end;
function Read: word;
begin
  Read := total
end;
end.
