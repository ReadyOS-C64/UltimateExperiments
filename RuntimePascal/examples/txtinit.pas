unit TxtInit;
interface function Value: word;
implementation
const
    Title = 'O''K';
    Empty = '';
var
    First, Second: string[6] = Title;
    Blank: string[2] = Empty;

function LocalTxt: word;
var
    Left, Right: string[6] = Title;
    Zero: string[2] = Empty;
begin
    Left := '';
    Exit(Length(Right) + Length(Zero))
end;

function Value: word;
begin
    First := '';
    Exit(Length(Second)*256 + Length(Blank) + LocalTxt())
end;
end.
