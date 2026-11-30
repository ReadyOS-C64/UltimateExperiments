unit GateUse;
interface function Value: word;
implementation
uses Guard;
const Probe: boolean = false;
      Default = Probe;
var granted: boolean = Default;
var score: word;

function Value: word;
begin
  granted := Probe and Allow(0)
             or Guard.Allow(300);
  score := 0;
  if granted then score := 100;
  Value := score + Count()
end;
end.
