unit Counter;
interface
function Value: word;
implementation
function Bump: word;
begin
  Bump := State.Next() + Far.Next()
end;
function Unused: word;
begin
  Unused := State.Read() + Far.Read()
end;
function Value: word;
begin
  Value := Bump()
end;
end.
