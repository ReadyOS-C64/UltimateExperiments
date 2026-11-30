unit ArrCall;
interface function Value: word;
implementation
var data: array[10..12] of word
  = (10, 20);
function Value: word;
begin
  Value := ArrMath.Bump(2, data)
end;
end.
