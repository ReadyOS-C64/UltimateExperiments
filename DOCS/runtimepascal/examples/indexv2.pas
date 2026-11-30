unit IndexLib;
interface
function Value: word;
implementation
var Cells: array[5..7] of word = ($1234, $5555, $7654);
var P: ^word;

procedure Bump(var N: word);
begin
  N := N + 1
end;

function Value: word;
begin
  P := @Cells[5];
  P[1] := $3468;
  Bump(P[1]);
  Exit(P[1] + 1)
end;
end.
