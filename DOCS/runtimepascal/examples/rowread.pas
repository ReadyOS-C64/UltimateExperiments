unit RowRead;
interface
function Second(var Row: array of word): word;
function Deref(P: ^word): word;
implementation
function Second(var Row: array of word): word;
begin
    Exit(Row[1])
end;
function Deref(P: ^word): word;
begin
    if P = nil then Exit(0);
    Exit(P^)
end;
end.
