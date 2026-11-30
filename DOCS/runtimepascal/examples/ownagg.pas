assembly unit OwnAgg;
interface
function Value: word;
function TextLen: word;
implementation
var Padding: array[255] of byte;
var Cells: array[10..11] of word = ($feff, $8342);
var Message: string[16] = 'AB';
function Value: word;
    .call ArrMath.Bump, #2, Cells
    lda #4
    .prepbyte
    .prepref Cells
    .callprep ArrMath.Bump
    .loadref Cells, #0
    .return
.endroutine
function TextLen: word;
    .prepref Message
    .callprep WrapStr.Frame
    .return
.endroutine
end.
