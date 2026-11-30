unit Chars;
interface
function Value: char;
implementation
const First: char = 'A';
var Mark: char = 'Z';
function Value: char;
begin
  if First < Mark then Mark := '!';
  Value := Mark
end;
end.
