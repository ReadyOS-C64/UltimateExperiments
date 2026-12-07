unit TagFmt;
interface
function Make(Prefix: string[8]; Total: word): string[7];
implementation

function Make(Prefix: string[8]; Total: word): string[7];
begin
  if Total >= $2000 then Exit(Prefix + ':HI');
  Exit(Prefix + ':LOW')
end;

end.
