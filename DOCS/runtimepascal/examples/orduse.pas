unit OrdUse;
interface
function Value: word;
implementation
function Value: word;
var Reading: byte;
begin
  Reading := OrdLib.Sample();
  if Reading < OrdLib.Limit() then
    if OrdLib.Limit() < (Reading + Reading) then Exit($1234);
  Exit(Reading)
end;
end.
