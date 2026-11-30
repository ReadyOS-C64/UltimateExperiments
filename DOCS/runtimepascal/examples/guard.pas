unit Guard;
interface
function Allow(id: word): boolean;
function Count: word;
implementation
var calls: reu word;

function Allow(id: word): boolean;
begin
  calls := calls + 1;
  Allow := id >= 300
end;

function Count: word;
begin
  Count := calls
end;
end.
