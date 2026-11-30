unit D;
interface function Value: byte;
implementation
const
  Step: byte = %1;
  Extra: byte = Step + %1;
function Value: byte;
begin
  (* Rebuild D against the same three libraries. *)
  Value := C.Value() + B.Value() + A.Value() + Extra
end;
end.
