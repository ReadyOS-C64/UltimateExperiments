unit StarLoom;
interface
procedure Main;
procedure Resume;
procedure Suspend;

implementation
var Suspends, Resumes, Ready: word;
var Bank, PortDir, Mode, Columns, Layout: word;

function Init: byte; external AppReu.Init;
function Acquire(Slot: word): word; external AppReu.Acquire;
function Peek(Addr: word): word; external LoomBar.Peek;
procedure Poke(Addr, Value: word); external LoomBar.Poke;
function MoveReu(Addr, Offset, Size: word): word; external LoomBar.MoveReu;
procedure PutChar(Ch: word); external LoomBar.PutChar;
procedure Glyph(Ch, Addr: word); external LoomBar.Glyph;
function GetKey: byte; external LoomBar.GetKey;
procedure BarsOn; external LoomBar.BarsOn;
procedure BarsOff; external LoomBar.BarsOff;
procedure Leave; external LoomBar.Leave;

function Pixel(X, Y: word): word;
var DX, DY: word;
begin
    if Y < 27 then Exit(0);
    if Y >= 150 then begin
        if (Y = 150) or (Y = 163) or (Y = 182) then Exit(15);
        if (X + Y) mod 32 < 4 then Exit(5);
        Exit(0)
    end;
    DX := X - 160;
    DY := Y - 89;
    if DX * DX + DY * DY < 3025 then
        if (Y < 95) or (Y mod 9 < 4) then Exit(15);
    Pixel := 0
end;

procedure MakeArt;
var Y, X, At, Row: word;
begin
    PutChar(147);
    PutChar(46);
    Y := 0;
    while Y < 200 do begin
        At := $8800 + Y mod 8;
        X := 2;
        while X < 320 do begin
            Poke(At, 16 * Pixel(X, Y) + Pixel(X + 4, Y));
            At := At + 8;
            X := X + 8
        end;
        Y := Y + 1;
        if Y mod 8 = 0 then begin
            Row := Y div 8 - 1;
            if MoveReu($8800, 320 * Row, 320) <> 0 then Exit
        end;
        if (Y = 64) or (Y = 128) then begin
            PutChar(32);
            PutChar(46)
        end
    end;
    Ready := 1
end;

procedure Counter(Tag, Num, Dest: word);
var Step, At, Left: word;
begin
    Glyph(Tag, Dest);
    At := Dest + 16;
    Left := Num;
    Step := 10000;
    while Step > 0 do begin
        Glyph(48 + Left div Step, At);
        Left := Left mod Step;
        Step := Step div 10;
        At := At + 8
    end
end;

procedure View;
var At: word;
begin
    if Ready = 0 then begin PutChar(63); Exit end;
    if MoveReu($a000, 0, $8000 + 8000) <> 0 then begin
        Ready := 0;
        Exit
    end;
    Counter(19, Suspends, $a150);
    Counter(18, Resumes, $a1f0);
    At := $8400;
    while At < $87e8 do begin Poke(At, $e0); At := At + 1 end;
    PortDir := Peek($dd02);
    Bank := Peek($dd00);
    Layout := Peek($d018);
    Columns := Peek($d016);
    Mode := Peek($d011) mod 128;
    Poke($dd02, PortDir div 4 * 4 + 3);
    Poke($dd00, Bank div 4 * 4 + 1);
    Poke($d018, $18);
    Poke($d016, 8);
    Poke($d011, $3b);
    BarsOn();
    while GetKey() <> 2 do begin end;
    Leave();
    Suspend()
end;

procedure Main;
begin
    if Init() = 0 then
        if Acquire(0) <= $ff then MakeArt();
    View()
end;

procedure Resume;
begin
    Resumes := Resumes + 1;
    if Init() = 0 then View() else Ready := 0
end;

procedure Suspend;
begin
    if Ready = 1 then begin
        BarsOff();
        Poke($d011, Mode);
        Poke($d016, Columns);
        Poke($d018, Layout);
        Poke($dd00, Bank);
        Poke($dd02, PortDir)
    end;
    Suspends := Suspends + 1
end;

end.
