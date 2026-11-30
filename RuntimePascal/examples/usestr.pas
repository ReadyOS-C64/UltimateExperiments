unit UseStr;
interface function Value: word;
implementation
uses StrOps;
var padding: array[255] of byte;
var item: string[8] = 'AB';
var score: word;

function Relay(var text: string): word;
begin
  Relay := Paint(1, text)
end;

function Value: word;
begin
  score := Relay(item);
  if item[2] = 'Z' then score := score + 256;
  Value := score
end;
end.
