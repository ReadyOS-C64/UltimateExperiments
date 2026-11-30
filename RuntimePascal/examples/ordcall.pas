unit OrdCall;
interface
function Value: word;

implementation
uses OrdOwn;

function Value: word;
begin Exit(OrdOwn.Put(258) + $2200) end;
end.
