assembly unit AsmRefs;
interface
procedure Put(n: word; p: ^word);
function ReadB(p: ^byte): byte;
function Bump(step: word; var bytes: array of word): word;
function Frame(var text: string): word;
implementation
procedure Put(n: word; p: ^word);
    .call PtrSink.Put, n, #3, p
    .return
.endroutine
function ReadB(p: ^byte): byte;
    .prepref p
    .callprep PtrSink.ReadOr
    .return
.endroutine
function Bump(step: word; var bytes: array of word): word;
    .local Work: word
    .loadarg step
    .store Work
    .load Work
    .prepare
    .prepref bytes
    .callprep ArrMath.Bump
    .return
.endroutine
function Frame(var text: string): word;
    .call WrapStr.Frame, text
    .return
.endroutine
end.
