unit AliasArr;
interface
type Count = word;
     Row = array[4..6] of Count;
function Value: Count;
implementation
type Rows = Row;
     Caption = string[8];
var cells: Rows = (10, 20);
var tagline: Caption = 'GO';
function Value: Count;
begin
  Value := ArrMath.Bump(Length(tagline), cells)
end;
end.
