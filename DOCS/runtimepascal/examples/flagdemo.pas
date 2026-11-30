unit FlagDemo;
interface function Value: word;
implementation
var accepted: boolean = true;
var settled: reu boolean;
var visits: word;

function Value: word;
begin
  settled := accepted and (visits < 2);
  if settled then visits := visits + 1;
  accepted := not settled or visits <> 2;
  Value := visits
end;
end.
