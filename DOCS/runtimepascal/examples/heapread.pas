unit Fetch;
interface
function Value: word;
implementation
function Value: word;
begin
  Value := Heap.Read(257, 255)
end;
end.
