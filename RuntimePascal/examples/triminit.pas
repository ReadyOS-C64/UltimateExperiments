assembly unit TrimInit;
interface
function Value: word;
function FarV: word;
var Pub: word = $abcd;
implementation
var GhostN: word = $dead;
var GhostF: reu word = $face;
var NearKeep: word = $5713;
var FarKeep: reu word = $00ff;
var GhostLo: array[255] of byte = (11, 22);
var Cells: array[2] of word = ($beef, $1234);
var GhostHi: array[253] of byte = (33, 44);
function Value: word;
    .local Saved: word
    lda @NearKeep
    ldx @NearKeep+1
    .store Saved
    .loadref Cells, #1
    .return
.endroutine
function FarV: word;
    .loadvar FarKeep
    .return
.endroutine
procedure Omitted;
    .loadvar GhostN
    .loadvar GhostF
    .loadref GhostLo, #0
    .loadref GhostHi, #0
    .return
.endroutine
end.
