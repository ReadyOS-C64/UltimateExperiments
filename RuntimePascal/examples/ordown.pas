unit OrdOwn;
interface
function Put(input: word): word;
function Peek: word;

implementation
type Color = (Red, Green, Blue);
     Shade = Green..Blue;
     Narrow = 256..258;
var cell: Narrow = 257;
    paint: Shade = Green;

function Put(input: word): word;
begin
  cell := input;
  paint := Blue;
  if paint = Green then Exit(0);
  case paint of Blue: Exit(cell); else Exit(1) end
end;

function Peek: word;
begin Exit(cell) end;
end.
