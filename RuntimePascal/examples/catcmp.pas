unit CatCmp;
interface function Value: word;
implementation
var Title: string[8] = 'AB';
function Value: word;
begin
    ByteSeq.Reset;
    if (Title + ByteSeq.Step(1)) = 'ABA' then
        if ByteSeq.Calls() = 1 then Exit(42);
    Exit(0)
end;
end.
