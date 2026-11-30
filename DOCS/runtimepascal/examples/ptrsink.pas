unit PtrSink;
interface
function ReadB(p: ^byte): byte;
procedure Put(a, b: word; p: ^word);
function ReadOr(p: ^byte): byte;
implementation

var sample: byte;

function ReadB(p: ^byte): byte;
begin
  ReadB := p^
end;

procedure Put(a, b: word; p: ^word);
begin
  p^ := a + b
end;

function ReadOr(p: ^byte): byte;
begin
  if nil = p then sample := 7
  else sample := p^;
  ReadOr := sample
end;
end.
