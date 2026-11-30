unit Grid;
interface
var Cells: array[128..130] of word =
    ($2000, $002A, $0001);
function Home: ^word;
implementation
function Home: ^word;
begin
    Exit(@Cells[128])
end;
end.
