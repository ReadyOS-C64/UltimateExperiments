unit ChrRun;
interface
function Value: word;
implementation
uses ChrFmt;

var text: string[12];

function Value: word;
begin
  text := 'AB';
  Mark(text);
  if text = '[AB!]' then Exit($1234);
  Exit(Length(text))
end;
end.
