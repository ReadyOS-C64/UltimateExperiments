unit SampRead;
interface
function Value: word;
function Own(Offset: word): word;
function Pull(Handle, Count: word): word;
function Drop(Handle: word): word;

implementation

function Value: word;
begin
  Exit(SampSend.Value())
end;

function Own(Offset: word): word;
begin
  Exit(Buf.Read(Offset))
end;

function Pull(Handle, Count: word): word;
begin
  Exit(Heap.Fetch(Handle, 1, Count))
end;

function Drop(Handle: word): word;
begin
  Exit(Heap.Free(Handle))
end;

end.
