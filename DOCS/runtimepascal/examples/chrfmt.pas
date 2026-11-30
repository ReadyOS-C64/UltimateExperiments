unit ChrFmt;
interface
procedure Mark(var text: string);
implementation

procedure Mark(var text: string);
var suffix: char = '!';
begin
  text := '[' + text + suffix + ']'
end;
end.
