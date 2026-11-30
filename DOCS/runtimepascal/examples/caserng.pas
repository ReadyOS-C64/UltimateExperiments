unit CaseRng;
interface
function Value: word;
implementation

function Band(code: word): word;
begin
  case code of
    0..9: Exit(1);
    10..99, 500: Exit(2);
    250..257: Exit(3);
  else
    Exit(4)
  end
end;

function Value: word;
begin
  Exit(Band(259) * 256 + Band(256))
end;
end.
