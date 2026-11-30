unit HeapDemo;
interface
function Value: word;
implementation
function Value: word;
begin
  Value := Heap.Alloc(513)
end;
end.
