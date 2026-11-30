assembly unit AsmMac;
interface function Value: word;
implementation

function Value: word;
    .local Total: word = 1
    .mcall AddPair, #20, #21
    .load Total
    .return

    .macro AddPair 2
        .mcall Add, \1
        .mcall Add, \2
    .endmacro

    .macro Add 1
        .call Math.Add, Total, \1
        .bne @@Save
        nop
        @@Save: .store Total
    .endmacro
.endroutine
end.
