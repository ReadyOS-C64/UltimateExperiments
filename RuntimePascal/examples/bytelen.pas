unit ByteLen;
interface function Value: word;
implementation
var Title: string[8] = 'ABC';
    Measured: word;
function Value: word;
begin
    ByteSeq.Reset;
    Measured := Length((Title + Title[1]) +
        (ByteSeq.Step(1) + ByteSeq.Step(Length('A' + 255))));
    Exit(Measured * 256 + ByteSeq.Calls())
end;
end.
