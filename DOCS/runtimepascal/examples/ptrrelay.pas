unit PtrRelay;
interface
procedure Pass(n: word; p: ^word);
implementation

procedure Pass(n: word; p: ^word);
begin
  PtrSink.Put(n, 2, p)
end;
end.
