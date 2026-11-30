unit UseRefs;
interface
function Value: word;
implementation
var n: word;
var cells: array[11..12] of word = (8, 20);
var message: string[16] = 'AB';
function Value: word;
begin
  AsmRefs.Put(256, @n);
  Value := n + AsmRefs.Bump(2, cells) + AsmRefs.Frame(message)
end;
end.
