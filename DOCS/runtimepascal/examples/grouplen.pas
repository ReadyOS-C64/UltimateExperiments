unit GroupLen;
interface function Value: word;
implementation
var Title: string[12] = 'Don''t';
function Value: word;
begin
    if Length((Title + '') +
               ('!' + Title)) <> 11 then
        Exit($FF00);
    Exit(Length(Title + '!') * 256 +
         Length('A' + ('BB' + '')))
end;
end.
