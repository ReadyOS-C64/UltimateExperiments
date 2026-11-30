unit Buffer;
interface
function Value: word;
implementation
uses Heap;
var handle: word;
var payload: reu word;
var saved: word;
var status: word;
function Value: word;
begin
  handle := Alloc(513);
  payload := 4660;
  status := Write(handle, 255, payload);
  saved := Read(handle, 255);
  status := Free(handle);
  Value := saved
end;
end.
