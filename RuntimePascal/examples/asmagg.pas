assembly unit AsmAgg;
interface
function Add(index: word; var items: array of word): word;
function Change(var text: string): byte;
implementation
function Add(index: word; var items: array of word): word;
    .loadref items, index
    clc
    adc #1
    bcc Store
    inx
Store:
    .storeref items, index
    .loadref items, index
    .return
.endroutine
function Change(var text: string): byte;
    lda #90
    .storeref text, #2
    .loadref text, #2
    .return
.endroutine
end.
