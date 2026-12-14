# Регистры RB_* (и неизвестные 0x88xx..0x8fxx), записанные в снятых IB (сгенерировано ibdec.py)

| offset | регистр | тип/align в xml | E1cz: значения (x кол-во) | E1cy: значения (x кол-во) |
| --- | --- | --- | --- | --- |
| 0x8800 | RB_BIN_CONTROL | - | 0x200361c x7; 0x4361c x1; 0x3c0361c x1; 0x361c x1 | 0x3c00000 x16; 0x2001c0c x5; 0x41c0c x1; 0x3c01c0c x1; ...(+1) |
| 0x8801 | RB_RENDER_CNTL | - | 0x90 x5 | 0x10090 x1 |
| 0x8802 | RB_RAS_MSAA_CNTL | - | 0x0 x1 | 0x0 x1 |
| 0x8803 | RB_DEST_MSAA_CNTL | - | 0x0 x5 | 0x0 x1 |
| 0x8804 | RB_SAMPLE_CONFIG | a6xx_sample_config | 0x0 x2 | 0x0 x2 |
| 0x8805 | RB_SAMPLE_LOCATION_0 | a6xx_sample_locations | 0x0 x2 | 0x0 x2 |
| 0x8806 | RB_SAMPLE_LOCATION_1 | a6xx_sample_locations | 0x0 x2 | 0x0 x2 |
| 0x880f | RB_SRGB_CNTL | - | 0x0 x1 | 0x0 x1 |
| 0x8811 | RB_UNKNOWN_8811 | - | 0x40 x2 | 0x40 x2 |
| 0x8818 | RB_UNKNOWN_8818 | - | 0x0 x2 | 0x0 x2 |
| 0x8822 | RB_MRT[0].BUF_INFO | - | 0x202 x2 | - |
| 0x8823 | RB_MRT[0].PITCH | uint | 0x1c x2 | - |
| 0x8824 | RB_MRT[0].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x8825 | RB_MRT[0].BASE | waddress align=1 | 0x24_0048c000 x2 | - |
| 0x8827 | RB_MRT[0].BASE_GMEM | - | 0x0 x2 | - |
| 0x882a | RB_MRT[1].BUF_INFO | - | 0x0 x2 | - |
| 0x882b | RB_MRT[1].PITCH | uint | 0x0 x2 | - |
| 0x882c | RB_MRT[1].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x882d | RB_MRT[1].BASE | waddress align=1 | 0x00_00000000 x2 | - |
| 0x882f | RB_MRT[1].BASE_GMEM | - | 0x0 x2 | - |
| 0x8832 | RB_MRT[2].BUF_INFO | - | 0x0 x2 | - |
| 0x8833 | RB_MRT[2].PITCH | uint | 0x0 x2 | - |
| 0x8834 | RB_MRT[2].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x8835 | RB_MRT[2].BASE | waddress align=1 | 0x00_00000000 x2 | - |
| 0x8837 | RB_MRT[2].BASE_GMEM | - | 0x0 x2 | - |
| 0x883a | RB_MRT[3].BUF_INFO | - | 0x0 x2 | - |
| 0x883b | RB_MRT[3].PITCH | uint | 0x0 x2 | - |
| 0x883c | RB_MRT[3].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x883d | RB_MRT[3].BASE | waddress align=1 | 0x00_00000000 x2 | - |
| 0x883f | RB_MRT[3].BASE_GMEM | - | 0x0 x2 | - |
| 0x8842 | RB_MRT[4].BUF_INFO | - | 0x0 x2 | - |
| 0x8843 | RB_MRT[4].PITCH | uint | 0x0 x2 | - |
| 0x8844 | RB_MRT[4].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x8845 | RB_MRT[4].BASE | waddress align=1 | 0x00_00000000 x2 | - |
| 0x8847 | RB_MRT[4].BASE_GMEM | - | 0x0 x2 | - |
| 0x884a | RB_MRT[5].BUF_INFO | - | 0x0 x2 | - |
| 0x884b | RB_MRT[5].PITCH | uint | 0x0 x2 | - |
| 0x884c | RB_MRT[5].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x884d | RB_MRT[5].BASE | waddress align=1 | 0x00_00000000 x2 | - |
| 0x884f | RB_MRT[5].BASE_GMEM | - | 0x0 x2 | - |
| 0x8852 | RB_MRT[6].BUF_INFO | - | 0x0 x2 | - |
| 0x8853 | RB_MRT[6].PITCH | uint | 0x0 x2 | - |
| 0x8854 | RB_MRT[6].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x8855 | RB_MRT[6].BASE | waddress align=1 | 0x00_00000000 x2 | - |
| 0x8857 | RB_MRT[6].BASE_GMEM | - | 0x0 x2 | - |
| 0x885a | RB_MRT[7].BUF_INFO | - | 0x0 x2 | - |
| 0x885b | RB_MRT[7].PITCH | uint | 0x0 x2 | - |
| 0x885c | RB_MRT[7].ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x885d | RB_MRT[7].BASE | waddress align=1 | 0x00_00000000 x2 | - |
| 0x885f | RB_MRT[7].BASE_GMEM | - | 0x0 x2 | - |
| 0x8870 | RB_DEPTH_PLANE_CNTL | - | 0x0 x7 | 0x0 x3 |
| 0x8872 | RB_DEPTH_BUFFER_INFO | - | 0x0 x2 | - |
| 0x8873 | RB_DEPTH_BUFFER_PITCH | uint | 0x0 x2 | - |
| 0x8874 | RB_DEPTH_BUFFER_ARRAY_PITCH | uint | 0x0 x2 | - |
| 0x8875 | RB_DEPTH_BUFFER_BASE | waddress align=64 | 0x00_00000000 x2 | - |
| 0x8877 | RB_DEPTH_BUFFER_BASE_GMEM | - | 0x0 x2 | - |
| 0x8878 | RB_Z_BOUNDS_MIN | float | 0x0 x2 | 0x0 x2 |
| 0x8879 | RB_Z_BOUNDS_MAX | float | 0x0 x2 | 0x0 x2 |
| 0x8881 | RB_STENCIL_INFO | - | 0x0 x2 | - |
| 0x8890 | RB_WINDOW_OFFSET | a6xx_reg_xy | 0x0 x1 | 0x0 x1 |
| 0x8891 | RB_SAMPLE_COUNT_CONTROL | - | 0x2 x2 | 0x2 x2 |
| 0x88c0 | RB_Z_CLAMP_MIN | float | 0x0 x1 | 0x0 x1 |
| 0x88c1 | RB_Z_CLAMP_MAX | float | 0x3f800000 x1 | 0x3f800000 x1 |
| 0x88d0 | RB_UNKNOWN_88D0 | - | 0x0 x2 | 0x0 x2 |
| 0x88d1 | RB_BLIT_SCISSOR_TL | a6xx_reg_xy | 0x0 x2 | 0x0 x2 |
| 0x88d2 | RB_BLIT_SCISSOR_BR | a6xx_reg_xy | 0x65f06bf x2 | 0x1bf02ff x2 |
| 0x88d3 | RB_BIN_CONTROL2 | - | 0x361c x1 | 0x1c0c x1 |
| 0x88d5 | RB_MSAA_CNTL | - | 0x0 x2 | 0x0 x2 |
| 0x88d6 | RB_BLIT_BASE_GMEM | - | 0x0 x2 | 0x0 x2 |
| 0x88d7 | RB_BLIT_DST_INFO | - | 0x103 x2 | 0x1807 x2 |
| 0x88d8 | RB_BLIT_DST | waddress align=64 | 0x24_0048c000 x2 | 0x24_0497e000 x2 |
| 0x88da | RB_BLIT_DST_PITCH | uint | 0x1c x2 | 0x30 x2 |
| 0x88db | RB_BLIT_DST_ARRAY_PITCH | uint | 0x0 x2 | 0x0 x2 |
| 0x88dc | RB_BLIT_FLAG_DST | waddress align=64 | - | 0x24_0497c000 x2 |
| 0x88de | RB_BLIT_FLAG_DST_PITCH | - | - | 0x1 x2 |
| 0x88e3 | RB_BLIT_INFO | - | 0x203 x1; 0x200 x1 | 0x203 x1; 0x200 x1 |
| 0x8900 | RB_DEPTH_FLAG_BUFFER_BASE | waddress align=64 | 0x00_00000000 x2 | - |
| 0x8902 | RB_DEPTH_FLAG_BUFFER_PITCH | - | 0x0 x2 | - |
| 0x8903 | RB_MRT_FLAG_BUFFER[0].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x8905 | RB_MRT_FLAG_BUFFER[0].PITCH | - | 0x0 x2 | - |
| 0x8906 | RB_MRT_FLAG_BUFFER[1].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x8908 | RB_MRT_FLAG_BUFFER[1].PITCH | - | 0x0 x2 | - |
| 0x8909 | RB_MRT_FLAG_BUFFER[2].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x890b | RB_MRT_FLAG_BUFFER[2].PITCH | - | 0x0 x2 | - |
| 0x890c | RB_MRT_FLAG_BUFFER[3].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x890e | RB_MRT_FLAG_BUFFER[3].PITCH | - | 0x0 x2 | - |
| 0x890f | RB_MRT_FLAG_BUFFER[4].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x8911 | RB_MRT_FLAG_BUFFER[4].PITCH | - | 0x0 x2 | - |
| 0x8912 | RB_MRT_FLAG_BUFFER[5].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x8914 | RB_MRT_FLAG_BUFFER[5].PITCH | - | 0x0 x2 | - |
| 0x8915 | RB_MRT_FLAG_BUFFER[6].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x8917 | RB_MRT_FLAG_BUFFER[6].PITCH | - | 0x0 x2 | - |
| 0x8918 | RB_MRT_FLAG_BUFFER[7].ADDR | waddress align=64 | 0x00_00000000 x2 | - |
| 0x891a | RB_MRT_FLAG_BUFFER[7].PITCH | - | 0x0 x2 | - |
| 0x8c00 | RB_2D_BLIT_CNTL | a6xx_2d_blit_cntl | 0xf00280 x1 | 0x5f00580 x3 |
| 0x8c01 | RB_2D_UNKNOWN_8C01 | - | 0x0 x1 | 0x0 x3 |
| 0x8c17 | RB_2D_DST_INFO | a6xx_2d_surf_info | 0x302 x1 | 0x5 x3 |
| 0x8c18 | RB_2D_DST | waddress align=64 | 0x24_0048c000 x1 | 0x24_03381000 x1; 0x24_04976000 x1; 0x24_023f4000 x1 |
| 0x8c1a | RB_2D_DST_PITCH | uint | 0x1c x1 | 0x1 x3 |
| 0x8c1b | RB_2D_DST_PLANE1 | waddress align=64 | 0x00_00000000 x1 | 0x00_00000000 x3 |
| 0x8c1d | RB_2D_DST_PLANE_PITCH | uint | 0x0 x1 | 0x0 x3 |
| 0x8c1e | RB_2D_DST_PLANE2 | waddress align=64 | 0x00_00000000 x1 | 0x00_00000000 x3 |
| 0x8c2c | RB_2D_SRC_SOLID_C0 | - | 0x0 x1 | 0x0 x3 |
| 0x8c2d | RB_2D_SRC_SOLID_C1 | - | 0x0 x1 | 0x0 x3 |
| 0x8c2e | RB_2D_SRC_SOLID_C2 | - | 0x0 x1 | 0x0 x3 |
| 0x8c2f | RB_2D_SRC_SOLID_C3 | - | 0x0 x1 | 0x0 x3 |
| 0x8e01 | RB_UNKNOWN_8E01 | - | 0x0 x5 | 0x0 x5 |
| 0x8e04 | RB_UNKNOWN_8E04 | - | 0x100000 x5 | 0x100000 x5 |
| 0x8e07 | RB_CCU_CNTL | - | 0x40000288 x5 | 0x40000288 x11 |
| 0x8e09 | ?UNK_8e09 | - | 0x4 x3 | 0x4 x3 |
