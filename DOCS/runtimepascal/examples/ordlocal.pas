unit OrdLocal;
interface
function Value: word;

implementation
type Window = 256..258;
     Shade = (Red, Green);
var input, k: word;

function Produce(x: word): Window;
begin Exit(x) end;

function Take(x: Window): word;
begin Exit(x) end;

function Value: word;
begin
  input := 257;
  for k := 1 to 3 step 2 do input := input + Ord(Green) - 1;
  Exit(Take(Produce(input)))
end;
end.
