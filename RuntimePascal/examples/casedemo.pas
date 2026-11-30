unit CaseDemo;
interface
function Value: word;
implementation
const Extended = $0100 + 9;
var calls, code: word;
function ReadKey: word;
begin
  calls := calls + 1;
  ReadKey := Extended
end;
function Value: word;
begin
  calls := 0;
  case ReadKey() of
    'A', 'B': code := 11;
    Extended: code := 21;
    else code := 99
  end;
  Value := code + calls
end;
end.
