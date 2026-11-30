unit RefOps;
interface
function Value: word;
function Letter: byte;
implementation
var n: word = $12ff;
var b: byte = 41;
var padding: array[255] of byte;
var cells: array[2] of word = ($feff, $8342);
var message: string[8] = 'AB';
var score: word;

function Value: word;
begin
  AsmPtr.IncW(@n);
  AsmPtr.IncB(@b);
  score := 0;
  if b = 42 then score := n + AsmAgg.Add(0, cells);
  Value := score
end;

function Letter: byte;
begin
  Letter := AsmAgg.Change(message)
end;
end.
