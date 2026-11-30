unit OrdSwch;
interface
function Value: word;
implementation
function Value: word;
var Reading: byte;
begin
  Reading := OrdLib.Sample();
  case Reading + OrdLib.Limit() of
    $0200..$0207: Exit($1234);
    $02ff: Exit(Reading);
    else Exit(0)
  end
end;
end.
