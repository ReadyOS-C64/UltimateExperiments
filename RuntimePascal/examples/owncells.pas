assembly unit OwnCells;
interface
function Value: word;
function Invalid: word;
function Peek: word;
implementation
var Padding: array[255] of byte;
var Cells: array[10..11] of word = ($feff, $a342);
function Value: word;
    .call PtrSink.Put, #$3400, #$56, @Cells[#0]
    .loadref Cells, #0
    .return
.endroutine
function Invalid: word;
    .call PtrSink.Put, #$1200, #$56, @Cells[#2]
    .return
.endroutine
function Peek: word;
    .loadref Cells, #0
    .return
.endroutine
end.
