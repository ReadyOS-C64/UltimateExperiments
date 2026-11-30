unit LenLit;
interface function Value: word;
implementation
function Value: word;
begin
    if Length('''') <> 1 then Exit(1);
    if Length('') <> 0 then Exit(2);
    Exit(Length('Don''t') * 256 +
         Length('!'))
end;
end.
