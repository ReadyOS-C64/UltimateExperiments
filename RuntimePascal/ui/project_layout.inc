desktop_project_control = $4900
desktop_project_control_end = $5a00
desktop_project_next = desktop_project_control+3
desktop_project_finish = desktop_project_control+6
desktop_project_worker = $7000

; The menu writes the manifest name here after restoring the screen. The
; controller copies it before handing any scratch RAM back to Emit.
desktop_project_name_length = $5b00
desktop_project_name = desktop_project_name_length+1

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
