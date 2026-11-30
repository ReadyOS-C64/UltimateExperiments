; The second comparison packet already reloads the native compiler stock.
; Keep the named worker in its checked tail.
named_string_seed_capacity = $b0
named_string_seed_stage = resume_asm_disk_end-2-named_string_seed_capacity

; The decoded Parse image ends before the last page of its bank extent.
named_string_owned_reu = edit_cache_reu-$100

; The shell's packed compiler tail has a checked pad before Emit matching.
; Suspend stages it after the last shell call and resume consumes it before
; the shell decoder replaces it. Bounds are checked by the packer.
named_string_handoff_bytes = $5a
save_named_strings_for_launcher = emit_import_signature_reu+$1000-named_string_handoff_bytes
restore_named_strings_on_resume = save_named_strings_for_launcher+14
