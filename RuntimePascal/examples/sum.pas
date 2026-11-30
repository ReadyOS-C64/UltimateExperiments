unit Sum;
interface
function Total: word;
implementation
function Read: word; external Math.Wide;
function Total: word;
begin
  Total := Read() + 513 + Math.Wide()
end;
end.
