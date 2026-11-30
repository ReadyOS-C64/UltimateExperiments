unit Store;
interface
function Value: word;
implementation
function Value: word;
begin
  Value := Heap.Write(256 + 1, 250 + 5, 4608 + 52)
end;
end.
