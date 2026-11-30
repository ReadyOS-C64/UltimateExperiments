assembly unit AsmPtr;
interface
procedure IncW(p: ^word);
procedure IncB(p: ^byte);
implementation
procedure IncW(p: ^word);
    .local Scratch: word
    .loadref p
    clc
    adc #1
    bcc Store
    inx
Store:
    .store Scratch
    .load Scratch
    .storeref p
    .return
.endroutine
procedure IncB(p: ^byte);
    .loadref p
    clc
    adc #1
    ldx #$ff
    .storeref p
    .return
.endroutine
end.
