# GPU0.PMCL: 12 компонентов (источник live.dsl, Method PMCL)

ENGINE_PSTATE_SET не считаются (qcdx их не регистрирует).

| idx | имя | HW_BLOCK | FSTATE | PSTATE_SET | PSTATE по наборам (набор:число) | ENGINE_PSTATE_SET (игнор) |
|---|---|---|---|---|---|---|
| 0 | PRIMDISPLAY_POWER_STATES | HW_BLOCK_MDP | 2 | 6 | 0:2, 1:2, 2:5, 3:10, 4:50, 5:2 | - |
| 1 | GRAPHICS_POWER_STATES | HW_BLOCK_GRAPHICS | 2 | 2 | 0:2, 1:2 | 2, 3 |
| 2 | MDPBLT_POWER_STATES | HW_BLOCK_MDP | 3 | 4 | 0:2, 1:2, 2:10, 3:56 | - |
| 3 | ROTATOR_POWER_STATES | HW_BLOCK_ROTATOR | 3 | 4 | 0:2, 1:2, 2:6, 3:56 | - |
| 4 | VIDEO_POWER_STATES | HW_BLOCK_VIDEO | 3 | 6 | 0:3, 1:3, 2:7, 3:111, 4:111, 5:4 | - |
| 5 | CRYPTO_POWER_STATES | HW_BLOCK_NONE | 2 | 3 | 0:2, 1:2, 2:1 | - |
| 6 | DP_POWER_STATES | HW_BLOCK_MDP | 2 | 6 | 0:2, 1:2, 2:10, 3:50, 4:2, 5:4 | - |
| 7 | EX2_POWER_STATES | HW_BLOCK_MDP | 2 | 6 | 0:2, 1:2, 2:10, 3:50, 4:2, 5:4 | - |
| 8 | EX3_POWER_STATES | HW_BLOCK_MDP | 2 | 6 | 0:2, 1:2, 2:10, 3:50, 4:2, 5:4 | - |
| 9 | EX4_POWER_STATES | HW_BLOCK_MDP | 2 | 6 | 0:2, 1:2, 2:10, 3:50, 4:2, 5:4 | - |
| 10 | EX5_POWER_STATES | HW_BLOCK_MDP | 2 | 6 | 0:2, 1:2, 2:10, 3:50, 4:2, 5:4 | - |
| 11 | EX6_POWER_STATES | HW_BLOCK_MDP | 2 | 6 | 0:2, 1:2, 2:10, 3:50, 4:2, 5:4 | - |

Примечание: у компонентов 2,3,4 по 3 FSTATE (в скелете сохранено то же число).
У компонента 1 ENGINE_PSTATE_SET 2,3 помечены, но не считаются.
