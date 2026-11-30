unit CountUse;
interface function Value: word;
implementation
var Title: string[8] = 'ABC';
function Value: word;
begin
    Exit(StrCount.Count(Title))
end;
end.
