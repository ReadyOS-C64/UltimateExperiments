assembly unit RecView;
interface
function Value: word;
function Tag: word;
function Trial: word;
implementation

function Value: word;
    .call Inspect.Value
    .return
.endroutine

function Tag: word;
    lda #1
    ldx #0
    .prepare
    .callprep Inspect.Read
    .return
.endroutine

function Trial: word;
    .call Inspect.Read, #2
    .return
.endroutine

end.
