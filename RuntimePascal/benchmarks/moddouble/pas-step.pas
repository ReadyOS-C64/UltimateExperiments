unit PasStep;
interface
function Step(value: word): word;
implementation

function Step(value: word): word;
var doubled: word;
begin
  doubled := value + value;
  if doubled >= 16381 then doubled := doubled - 16381;
  Step := doubled
end;
end.
