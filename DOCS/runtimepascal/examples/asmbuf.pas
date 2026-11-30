assembly unit AsmBuf;
interface
function Value: word;
function Read: word;
implementation
function Value: word;
    .local Handle: word
    .call Heap.Alloc, #512
    .store Handle
    .call Buf.Write, #510, #$beef
    .call Heap.Stash, Handle, #0, #512
    .call Buf.Write, #510, #0
    .call Heap.Fetch, Handle, #0, #512
    .call Heap.Free, Handle
    .call Buf.Read, #510
    .return
.endroutine
function Read: word;
    .call Buf.Read, #510
    .return
.endroutine
end.
