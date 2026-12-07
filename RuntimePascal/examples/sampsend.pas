assembly unit SampSend;
interface
function Value: word;
function Pack: word;
function Save(Handle, Count: word): word;
procedure Mark(Reading: word);

implementation

function Value: word;
    .call Buf.Read, #0
    .return
.endroutine

function Pack: word;
    .local Block: word
    .local Reading: word
    .call Heap.Alloc, #5
    cpx #0
    bne Stage
    cmp #0
    bne Stage
    .return
Stage:
    .store Block
    .call Session.Recall, #0
    .store Reading
    .call Buf.Write, #0, Reading
    .call Session.Recall, #1
    .store Reading
    .call Buf.Write, #2, Reading
    .call Heap.Stash, Block, #1, #4
    cpx #0
    bne Failed
    cmp #4
    bne Failed
    .load Block
    .return
Failed:
    .call Heap.Free, Block
    lda #0
    ldx #0
    .return
.endroutine

function Save(Handle, Count: word): word;
    .call Heap.Stash, Handle, #1, Count
    .return
.endroutine

procedure Mark(Reading: word);
    .call Buf.Write, #0, Reading
    .return
.endroutine

end.
