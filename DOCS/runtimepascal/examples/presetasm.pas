assembly unit Preset;
interface
function Value: word;
procedure Restore;
implementation
type Reading = record Total, TagCode: word end;
     Packet = record Kind: byte; Inside: Reading end;
     ReadPtr = ^Reading;
var Saved: Packet = (1, ($2155, $0652));

function ReadTot(P: ReadPtr): word;
    .loadref P^.Total
    .return
.endroutine

function ReadTag(P: ReadPtr): word;
    .loadref P^.TagCode
    .return
.endroutine

function Value: word;
    .call ReadTot, @Saved.Inside
    .return
.endroutine

procedure Restore;
    .local LoWord: word
    .local TagWord: word
    .call ReadTot, @Saved.Inside
    .store LoWord
    .call ReadTag, @Saved.Inside
    .store TagWord
    .call Session.Remember, LoWord, TagWord
    .return
.endroutine

end.
