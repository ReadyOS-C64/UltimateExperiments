unit WrapStr;
interface
function Frame(var item: string): word;
implementation
var padding: array[253] of byte;
var saved: string[24];

function Frame(var item: string): word;
begin
  saved := '[' + item + ']';
  item := saved + '' + item;
  Frame := Length(item)
end;
end.
