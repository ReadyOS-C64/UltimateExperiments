assembly unit AsmXVar;
interface
function Value: word;
implementation
var Count: word; external AsmState.Count;

function Value: word;
    .loadvar AsmState.Count
    clc
    adc #2
    bcc Write
    inx
Write:
    .storevar Count
    .loadvar AsmState.Count
    .return
.endroutine
end.
