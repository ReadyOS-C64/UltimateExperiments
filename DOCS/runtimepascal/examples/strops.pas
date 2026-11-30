unit StrOps;
interface
function Paint(code: word; var text: string): word;
implementation

function Paint(code: word; var text: string): word;
begin
  if (code = 1) and (Length(text) > 1) then
    if text[2] = 'B' then text[2] := 'Z'
    else text[2] := 'Y';
  Paint := Length(text)
end;
end.
