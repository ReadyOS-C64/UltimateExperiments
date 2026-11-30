unit PasIn;
interface
function Value: word;
implementation
var state, remain: word;

function Value: word;
begin
  state := 12345;
  remain := 5000;
  repeat
    state := state + state;
    if state >= 16381 then state := state - 16381;
    remain := remain - 1
  until remain = 0;
  Value := state
end;
end.
