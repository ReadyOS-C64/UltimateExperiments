unit D;
interface function Value: byte;
implementation function Value: byte;
begin Value := A.Value() + B.Value() + C.Value() + 1 end;
end.
