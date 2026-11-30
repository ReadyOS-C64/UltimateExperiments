unit SaveRes;
interface
function Value: word;
implementation
var Count: word;

procedure Touch;
begin
  Count := Count + 1
end;

function Value: word;
begin
  if Count = 0 then begin
    Value := $0400;
    Touch();
    Result := Value + Count
  end else Result := $04ff;
  Count := 0
end;
end.
