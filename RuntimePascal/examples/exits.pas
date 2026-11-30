unit Exits;
interface
function Value: word;
function Ready(id: word): boolean;
procedure Touch(id: word);
function Count: word;
implementation
var seen: reu word;

function Value: word;
begin
  Exit($1234)
end;

function Ready(id: word): boolean;
begin
  if id < 3 then Exit(false)
  else Exit(id = 3)
end;

procedure Touch(id: word);
begin
  if id = 0 then Exit;
  seen := seen + id
end;

function Count: word;
begin
  Count := seen
end;
end.
