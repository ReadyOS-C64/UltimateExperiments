unit TryWrap;
interface
function Value: word;
implementation
var padding: array[255] of byte;
var item: string[20] = 'AB';
var score: word;

function Value: word;
begin
  score := WrapStr.Frame(item);
  if item[Length(item)] = 'B' then
    score := score + 256;
  Value := score
end;
end.
