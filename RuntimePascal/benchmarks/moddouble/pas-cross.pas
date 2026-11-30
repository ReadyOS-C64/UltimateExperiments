unit PasCross;
interface
function Value: word;
implementation
uses PasStep;
var state, remain: word;

function Value: word;
begin
  state := 12345;
  remain := 5000;
  repeat
    state := PasStep.Step(state);
    remain := remain - 1
  until remain = 0;
  Value := state
end;
end.
