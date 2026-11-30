unit FramePtr;
interface
function Value: word;
implementation
uses PtrSink;

type CellPtr = ^word;
var cells: array[2] of word;

function Value: word;
var cursor, saved: CellPtr = nil;
begin
  cursor := @cells[1];
  saved := cursor;
  if cursor <> nil then begin
    cursor^ := $1200;
    Put(cursor^, $0034, saved)
  end;
  Exit(saved^)
end;
end.
