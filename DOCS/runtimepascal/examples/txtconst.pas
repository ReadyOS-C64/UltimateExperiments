unit TxtConst;
interface
function Value: word;
implementation
const
    Title = 'O''K';
    Suffix = '!R';
    Blank = '';
    Letter = 'A';
var msg: string[10];

function Shadow(Title: byte): byte;
begin
    if Title = 7 then Exit(1) else Exit(0)
end;

function Value: word;
begin
    msg := (Title + Blank) + Suffix;
    if msg = (Title + Suffix) then
        Exit(Length(Title)*256 + Length(msg) + Shadow(7))
    else Exit(Letter)
end;
end.
