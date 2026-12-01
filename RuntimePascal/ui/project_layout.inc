desktop_project_control = $4900
desktop_project_control_end = $5c00
desktop_project_next = desktop_project_control+3
desktop_project_finish = desktop_project_control+6
desktop_project_compile_module = desktop_project_control+9
desktop_project_worker = $7000
desktop_project_worker_end = $7e00

; The menu writes the manifest name here after restoring the screen. The
; controller copies it before handing any scratch RAM back to Emit.
desktop_project_name_length = $5ce0
desktop_project_name = desktop_project_name_length+1
!if desktop_project_name+16 > $5d00 { !error "Project name overlaps the compiler's call helpers" }

; The Pascal compiler borrows the Assembly worker window. A copy of the
; ordinary compiler pages stays under KERNAL while a project is active.
desktop_project_pascal = $e000
desktop_project_pascal_nmi = desktop_project_pascal+3
desktop_project_pascal_end = $ec00
desktop_project_compiler_backup = $ec00
desktop_project_pascal_buffer = $fa00
desktop_project_pascal_metadata = $fb00
desktop_project_worker_backup = $d000
desktop_project_worker_pages = (desktop_project_worker_end-desktop_project_worker)/$100
!if desktop_project_pascal_end > desktop_project_compiler_backup { !error "Pascal code overlaps the compiler backup" }
!if desktop_project_compiler_backup+desktop_project_worker_pages*$100 > desktop_project_pascal_buffer { !error "Compiler backup overlaps Pascal output" }
!if desktop_project_pascal_buffer+$100 > desktop_project_pascal_metadata { !error "Pascal output overlaps linker metadata" }
!if desktop_project_worker_backup+desktop_project_worker_pages*$100 > $e000 { !error "Assembly worker backup leaves RAM under I/O" }

; The wide bank holds image, exports and recipes below these two extents.
desktop_project_source_reu = $d600
desktop_project_control_reu = $eb00

desktop_project_basic = $a0
desktop_project_readyos = $a1
desktop_project_install = $a2

desktop_project_eof = $ff
desktop_project_bad_list = $80
desktop_project_bad_input = $81
desktop_project_bad_code = $82
desktop_project_bad_link = $83
desktop_project_bad_dma = $84
desktop_project_bad_signature = $85
desktop_project_bad_reu_library = $86
desktop_project_reu_library_full = $87
