unit StmtPage;
interface
function Value: word;

implementation
var N: word = 2;

{ A private body fills the first statement window. }
procedure Spare;
begin
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit; Exit; Exit;
  Exit; Exit; Exit; Exit;
end;

function First: word;
begin
  while N <= 2 do begin
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1
  end;
  First := N
end;

function Second: word;
begin
  if N > 30 then begin
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1;
    N := N + 1
  end;
  Second := N + 3
end;

function Value: word;
begin
  Value := First() + Second()
end;
end.
