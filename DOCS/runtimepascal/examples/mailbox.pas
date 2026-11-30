unit Mailbox;
interface
function Swap(outbox: word; var item: string): word;
implementation
var padding: array[253] of byte;
var saved: string[12] = 'INIT';

function Swap(outbox: word; var item: string): word;
begin
  if outbox = 0 then
    saved := item
  else
    item := saved;
  Swap := Length(saved)
end;
end.
