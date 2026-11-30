assembly unit AsmIndex;
interface
function Value: word;
function Narrow: byte;
procedure Bounds;
function Keep: word;
implementation
var Pad: array[255] of byte;
var Cells: array[5..7] of word = ($1234, $246A, $5678);
var Tail: array[2] of word = ($7654, $4321);
var Bytes: array[2] of byte = ($12, $4D);
function Value: word;
    .call IxRead.NextWord, @Cells[#0]
    .return
.endroutine
function Narrow: byte;
    .prepref @Bytes[#0]
    .callprep IxRead.NextByte
    .return
.endroutine
procedure Bounds;
    .call IxRead.TooFar, @Cells[#0]
    .return
.endroutine
function Keep: word;
    .loadref Tail, #0
    .return
.endroutine
end.
