unit TagFmt;
interface
function Make(Prefix: string[8]; Total: word): string[8];
implementation
const Normal = ':OK';
      Raised = ':HIGH';

function Make(Prefix: string[8]; Total: word): string[8];
begin
  if Total >= $2000 then Exit(Prefix + Raised);
  Exit(Prefix + Normal)
end;

end.
