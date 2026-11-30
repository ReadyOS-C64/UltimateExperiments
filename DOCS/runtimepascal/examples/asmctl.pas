assembly unit MacCtl; interface function Value: byte;
implementation
const Enabled = 1; Disabled = 0; Count = 5;
function Value: byte;
    lda #7
    .mcall AddSome, #7
    rts
    .macro AddSome 1
        .assert Enabled
        .assert \1
        .if Disabled
            .mcall Never
        .else
            .repeat Count
                .if $0100
                    clc
                    adc \1
                .else
                    .mcall Never
                .endif
            .endrep
            .repeat %0
                .mcall Never
            .endrep
        .endif
    .endmacro
.endroutine
end.
