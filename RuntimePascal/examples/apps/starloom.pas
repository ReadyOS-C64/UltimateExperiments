unit StarLoom;
interface
procedure Main;
procedure Resume;
procedure Suspend;

implementation
var Suspends, Resumes: word;
var Ready: word;

function ReuInit: byte; external AppReu.Init;
function Acquire(Slot: word): word; external AppReu.Acquire;
function Strip(Row: word): word; external LoomArt.Strip;
function Fetch: word; external LoomArt.Fetch;
procedure Clear; external LoomBar.Clear;
procedure Dot; external LoomBar.Dot;
procedure Error; external LoomBar.Error;
procedure Show; external LoomBar.Show;
procedure Draw(S, R: word); external LoomHud.Draw;
procedure BarsOff; external LoomBar.BarsOff;
procedure WaitKey; external LoomBar.WaitKey;

procedure MakeArt;
var Row, Status: word;
begin
    Clear();
    Dot();
    Row := 0;
    Status := 0;
    while (Row < 25) and (Status = 0) do begin
        Status := Strip(Row);
        Row := Row + 1;
        if Row = 8 then Dot();
        if Row = 16 then Dot()
    end;
    if Status = 0 then Ready := 1
end;

procedure View;
begin
    if Ready = 1 then begin
        if Fetch() = 0 then begin
            Draw(Suspends, Resumes);
            Show();
            WaitKey()
        end else Error()
    end else Error()
end;

procedure Main;
var Status: byte;
begin
    Status := ReuInit();
    if Status = 0 then begin
        if Acquire(0) <= $ff then MakeArt()
    end;
    View()
end;

procedure Resume;
var Status: byte;
begin
    Resumes := Resumes + 1;
    Status := ReuInit();
    if Status = 0 then View() else Error()
end;

procedure Suspend;
begin
    BarsOff();
    Suspends := Suspends + 1
end;

end.
