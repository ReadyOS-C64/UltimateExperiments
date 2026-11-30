unit StrCount;
interface
function Count(var Text: string): word;
implementation
var Suffix: string[8] = '!!';
function Count(var Text: string): word;
begin
    Exit(Length(('' + Text) +
                (Suffix + Text)))
end;
end.
