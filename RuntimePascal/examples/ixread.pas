unit IxRead;
interface
function NextWord(p: ^word): word;
function NextByte(p: ^byte): byte;
procedure TooFar(p: ^word);
implementation
function NextWord(p: ^word): word;
begin
    Exit(p[1])
end;
function NextByte(p: ^byte): byte;
begin
    Exit(p[1])
end;
procedure TooFar(p: ^word);
begin
    p[3] := $9999
end;
end.
