assembly unit AsmState;
interface
var Count: word = $0100;
function Value: word;
function RemoteV: word;
implementation
var Remote: reu word = $fe05;
function Value: word;
    .loadvar Count
    clc
    adc #1
    bcc Store
    inx
Store:
    .storevar Count
    .loadvar Remote
    clc
    adc #1
    .storevar Remote
    .loadvar Count
    .return
.endroutine
function RemoteV: word;
    .loadvar Remote
    .return
.endroutine
end.
