unit Math;
interface
function Small: byte;
function Wide: word;
implementation
function Wide: word;
begin
  Wide := 50000 + 1000
end;
function Small: byte;
begin
  Small := 250
end;
end.
