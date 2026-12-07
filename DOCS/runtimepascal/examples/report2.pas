unit Report;
interface
function Value: word;
function Tag: word;
procedure Save;
function Saved(Which: word): word;
implementation

function Value: word;
begin
  Exit(Session.Value())
end;

function TagFor(Total: word): word;
var Ticket: string[8];
begin
  Ticket := TagFmt.Make('G', Total);
  Exit(Length(Ticket) * 256 + Ticket[Length(Ticket)])
end;

function Tag: word;
begin
  Exit(TagFor(Session.Value()))
end;

procedure Save;
var Total: word;
begin
  Total := Session.Value();
  Session.Remember(Total, TagFor(Total))
end;

function Saved(Which: word): word;
begin
  Exit(Session.Recall(Which))
end;

end.
