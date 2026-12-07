unit Report;
interface
function Value: word;
function Tag: word;
implementation

function Value: word;
begin
  Exit(Session.Value())
end;

function Tag: word;
var Ticket: string[8];
begin
  Ticket := TagFmt.Make('G', Session.Value());
  Exit(Length(Ticket) * 256 + Ticket[Length(Ticket)])
end;

end.
