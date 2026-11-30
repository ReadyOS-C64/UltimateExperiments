!zone array_work_read
array_work_read:
    lda array_work_pages,y
    sta .load+2
.load:
    lda array_initial_work,x
    rts
array_work_pages: !byte >array_initial_work,>array_initial_upper

!zone prepare_array_initializer
prepare_array_initializer:
    lda array_init_present
    bne .done
    inc array_init_present
    ; The page flag records the DLL's start even if this is its second page.
    lda execution_page_flags+(>array_initial_work)-(>module_ram)
    beq +
    ldy #>(array_initial_work+$100)
    jsr park_execution_range
+   lda #0
    ldx #0
-   sta array_initial_work,x
    sta array_initial_upper,x
    inx
    bne -
.done:
    rts

; The high bit records data written to the upper initializer page.
!zone array_initializer_put
array_initializer_put:
    pha
    ldy array_initializer_cursor+1
    beq +
    lda #$80
    sta array_init_present
+   lda array_work_pages,y
    sta .store+2
    ldx array_initializer_cursor
    pla
.store:
    sta array_initial_work,x
    inc array_initializer_cursor
    bne +
    inc array_initializer_cursor+1
+   rts
