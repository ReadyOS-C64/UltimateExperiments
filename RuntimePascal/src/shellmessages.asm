; Bytes $80-$ff in static shell messages index zero-terminated PETSCII
; fragments. File names and editor screen codes use their own printers.
!macro fragment ~.token, .text {
    .token = $80 + * - message_fragments
    !text .text,0
}

message_fragments:
    +fragment ~msg_ctrl,"CTRL-"
    +fragment ~msg_source,"SOURCE"
    +fragment ~msg_runtime,"RUNTIME PASCAL"
    +fragment ~msg_load,"LOAD"
    +fragment ~msg_release," RELEASE"
    +fragment ~msg_dll,"DLL "
    +fragment ~msg_ed,"ED"
    +fragment ~msg_port,"PORT"
    +fragment ~msg_unit,"UNIT"
    +fragment ~msg_library,"LIBRARY"
    +fragment ~msg_dependency,"DEPENDENCY "
    +fragment ~msg_not," NOT "
    +fragment ~msg_cancel," (STOP CANCELS): "
msg_clear = $80 + * - message_fragments
    !byte 147,0
!if *-message_fragments > $80 { !error "shell message fragments exceed seven-bit offsets" }

banner: !text msg_clear,msg_runtime,13,0
no_reu: !text 13,msg_runtime," NEEDS AN REU",13,0
published: !text 13,"PUBLISH",msg_ed,0
selected: !text 13,msg_unit," ",0
source_status: !text 13,msg_source," ",0
untitled: !text "UNTITL",msg_ed,0
edited: !text " (EDIT",msg_ed,")",0
no_selection: !text 13,"NO ",msg_dll,"SELECT",msg_ed,13,0
library_title: !text 13,msg_dll,msg_library,13,0
empty_library: !text 13,msg_dll,msg_library," EMPTY",13,0
resident_dll: !text " RESIDENT",13,0
parked_dll: !text " PARK",msg_ed,13,0
parked: !text 13,"LINK",msg_ed," RAM",msg_release,"D",13,0
parked_one: !text 13,msg_dll,"RAM",msg_release,"D",13,0
unloaded: !text 13,msg_dll,"UN",msg_load,msg_ed,13,0
cleared: !text 13,msg_source," CLEAR",msg_ed,13,0
procedure_done: !text 13,"PROCEDURE COMPLETE",0
result: !text 13,"RESULT $",0
error_text: !text 13,"ERROR $",0
library_file_text: !text 13,"FILE ",0
import_error_text: !text " IM",msg_port," ",0
expected_export_text: !text 13,"EXPECT",msg_ed," EX",msg_port," ",0
link_reason_lo:
    !byte <unit_missing_text,<export_missing_text,<signature_mismatch_text,<self_reference_text
    !byte <dependency_cycle_text,<disk_name_text,<export_name_text,<signature_mismatch_text,<export_removed_text
link_reason_hi:
    !byte >unit_missing_text,>export_missing_text,>signature_mismatch_text,>self_reference_text
    !byte >dependency_cycle_text,>disk_name_text,>export_name_text,>signature_mismatch_text,>export_removed_text
unit_missing_text: !text msg_unit,msg_not,msg_load,msg_ed,0
export_missing_text: !text "EX",msg_port,msg_not,"FOUND",0
signature_mismatch_text: !text "SIGNATURE MISMATCH",0
self_reference_text: !text "IM",msg_port,"S ITS OWN ",msg_unit,0
export_name_text: !text "NAME OR ORDER CHANG",msg_ed,0
export_removed_text: !text "EX",msg_port," REMOV",msg_ed,0
dependency_cycle_text: !text msg_dependency,"CYCLE",0
disk_name_text: !text "INVALID ",msg_dependency,"FILENAME",0
uses_ambiguous_text: !text 13,"AMBIGUOUS ROUTINE IN USES",0
uses_missing_text: !text 13,"USES ",msg_unit,msg_not,msg_load,msg_ed,0
