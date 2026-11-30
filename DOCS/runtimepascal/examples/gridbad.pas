unit Grid;
interface
var Cells: array[127..129] of word =
    ($3000, $002A, $0001);
function Home: ^word;
implementation
function Home: ^word;
begin
    Exit(@Cells[127])
end;
end.
