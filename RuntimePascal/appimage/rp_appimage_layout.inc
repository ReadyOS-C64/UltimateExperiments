!ifndef rp_image_layout {
rp_image_layout = 1
rp_image_readyos = 0
rp_image_standalone = 1
rp_image_start = $1000
!ifdef rp_image_cpu_object {
    rp_image_max_size = $300
    !if (<rp_image_cpu_object) | (<rp_image_buffer) { !error "CPU image pages must be aligned" }
} else {
    rp_image_max_size = $b600       ; through $c5ff, before the ReadyOS shim
    rp_image_has_dma = 1
}
!ifdef rp_image_installer { rp_image_has_dma = 1 }
rp_image_err_extent = 1
rp_image_err_filename = 2
rp_image_err_reu = 3
rp_image_err_io = 4
rp_image_err_exists = 5
}
