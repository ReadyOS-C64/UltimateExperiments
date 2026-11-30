unit Locals;
interface
function Value: word;
function Score(n: word): word;
implementation
const Base: word = $0100;
      Enabled = true;
var tally: word = $3000;

function Bump(n: word): word;
var tally: word = Base;
begin
  tally := tally + n;
  Exit(tally)
end;

function Score(n: word): word;
var tally, saved: word = Base;
    i: byte;
    allow: boolean = Enabled;
begin
  saved := Bump(n);
  for i := 1 to 3 do tally := tally + 1;
  if allow then Exit(saved + tally + n);
  Exit(0)
end;

function Value: word;
begin
  Value := tally + Score(4)
end;
end.
