unit GridTune;
interface
function Value: word;
function ReadAt(Offset: word): word;
procedure SetAt(Offset, Reading: word);
implementation

function Value: word;
begin
  Exit(ReadAt(1))
end;

function ReadAt(Offset: word): word;
begin
  Exit(Grid.Home()[Offset])
end;

procedure SetAt(Offset, Reading: word);
begin
  Grid.Home()[Offset] := Reading
end;

end.
