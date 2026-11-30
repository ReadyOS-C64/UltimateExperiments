unit OrdLib;
interface
function Sample: byte;
function Limit: word;
implementation
function Sample: byte;
begin Exit($ff) end;
function Limit: word;
begin Exit($0200) end;
end.
