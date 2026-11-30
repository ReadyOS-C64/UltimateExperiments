unit Bulk;
interface
function Value: word;
implementation
var handle: word;
var status: word;
var result: word;
function Value: word;
begin
  handle := Heap.Alloc(768);
  status := Buf.Write(255, 4660);
  status := Heap.Stash(handle, 127, 512);
  status := Buf.Write(255, 0);
  status := Heap.Fetch(handle, 127, 512);
  result := Buf.Read(255);
  status := Heap.Free(handle);
  Value := result
end;
end.
