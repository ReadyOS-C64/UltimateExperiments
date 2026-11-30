unit PasLocal;
interface
function Value: word;
implementation
var state, remain: word;

function Step(value: word): word;
var doubled: word;
begin
  doubled := value + value;
  if doubled >= 16381 then doubled := doubled - 16381;
  Step := doubled
end;

function Value: word;
begin
  state := 12345;
  remain := 5000;
  repeat
    state := Step(state);
    remain := remain - 1
  until remain = 0;
  Value := state
end;
end.
