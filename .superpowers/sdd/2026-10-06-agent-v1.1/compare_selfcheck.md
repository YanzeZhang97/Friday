# v1 against v1copy: report tables side by side

v1: `/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/agent_report.json`; v1copy: `/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/agent_report.json`. Numbers as in the JSON (3 decimals); "diff" is v1's point minus v1copy's.

## Gates

| gate | v1 scene 2 | v1 scene 1 | v1 verdict | v1copy scene 2 | v1copy scene 1 | v1copy verdict |
|---|---|---|---|---|---|---|
| E-1 | pass | pass | **True** | pass | pass | **True** |
| E-2 | pass | pass | **True** | pass | pass | **True** |
| E-3 | pass | fail | **False** | pass | fail | **False** |
| E-4 | fail | fail | **False** | fail | fail | **False** |
| E-5 | fail | fail | **False** | fail | fail | **False** |

## Scene 2

δ (B2 against B2rep): v1 0.000, v1copy 0.000.

### Success per plan [95 % CI] (episodes)

| arm | v1 | v1copy | diff |
|---|---|---|---|
| B0 | 0.532 [0.426, 0.620] (432) | 0.532 [0.426, 0.620] (432) | +0.000 |
| B1 | 0.743 [0.687, 0.810] (432) | 0.743 [0.687, 0.810] (432) | +0.000 |
| B2 | 0.833 [0.762, 0.894] (432) | 0.833 [0.762, 0.894] (432) | +0.000 |
| B2rep | 0.833 [0.762, 0.894] (432) | 0.833 [0.762, 0.894] (432) | +0.000 |
| B2-noask | 0.583 [0.479, 0.681] (144) | 0.583 [0.479, 0.681] (144) | +0.000 |
| B2-noobserve | 0.812 [0.743, 0.882] (144) | 0.812 [0.743, 0.882] (144) | +0.000 |
| B2-noverify | 0.833 [0.778, 0.889] (144) | 0.833 [0.778, 0.889] (144) | +0.000 |
| B2-fixed | 0.771 [0.688, 0.847] (144) | 0.771 [0.688, 0.847] (144) | +0.000 |
| B2-frozen | 0.826 [0.764, 0.882] (144) | 0.826 [0.764, 0.882] (144) | +0.000 |
| B2-noproactive | 0.833 [0.778, 0.889] (144) | 0.833 [0.778, 0.889] (144) | +0.000 |

### Paired differences per plan [95 % CI] (pairs)

| pair | v1 | v1copy |
|---|---|---|
| B2-B0 | +0.301 [+0.224, +0.405] (432) | +0.301 [+0.224, +0.405] (432) |
| B2-B1 | +0.090 [+0.039, +0.134] (432) | +0.090 [+0.039, +0.134] (432) |
| B2-B2-noask | +0.264 [+0.174, +0.354] (144) | +0.264 [+0.174, +0.354] (144) |
| B2-B2-noobserve | +0.035 [+0.000, +0.076] (144) | +0.035 [+0.000, +0.076] (144) |
| B2-B2-noverify | +0.014 [-0.063, +0.076] (144) | +0.014 [-0.063, +0.076] (144) |
| B2-B2-fixed | +0.076 [+0.014, +0.139] (144) | +0.076 [+0.014, +0.139] (144) |
| B2-B2-frozen | +0.021 [-0.042, +0.069] (144) | +0.021 [-0.042, +0.069] (144) |
| B2-B2-noproactive | +0.014 [-0.049, +0.062] (144) | +0.014 [-0.049, +0.062] (144) |
| B2-noask-B0 | +0.042 [-0.083, +0.188] (144) | +0.042 [-0.083, +0.188] (144) |
| B2-noobserve-B0 | +0.271 [+0.188, +0.368] (144) | +0.271 [+0.188, +0.368] (144) |
| B2-noverify-B0 | +0.292 [+0.181, +0.431] (144) | +0.292 [+0.181, +0.431] (144) |
| B2-fixed-B0 | +0.229 [+0.132, +0.340] (144) | +0.229 [+0.132, +0.340] (144) |
| B2-frozen-B0 | +0.285 [+0.194, +0.396] (144) | +0.285 [+0.194, +0.396] (144) |
| B2-noproactive-B0 | +0.292 [+0.188, +0.417] (144) | +0.292 [+0.188, +0.417] (144) |
| B2-noask-B1 | -0.181 [-0.271, -0.083] (144) | -0.181 [-0.271, -0.083] (144) |
| B2-noobserve-B1 | +0.049 [-0.021, +0.118] (144) | +0.049 [-0.021, +0.118] (144) |
| B2-noverify-B1 | +0.069 [+0.007, +0.132] (144) | +0.069 [+0.007, +0.132] (144) |
| B2-fixed-B1 | +0.007 [-0.062, +0.076] (144) | +0.007 [-0.062, +0.076] (144) |
| B2-frozen-B1 | +0.062 [+0.000, +0.118] (144) | +0.062 [+0.000, +0.118] (144) |
| B2-noproactive-B1 | +0.069 [+0.014, +0.125] (144) | +0.069 [+0.014, +0.125] (144) |

### Identity: target right before acting [95 % CI] (episodes with an act, of all) and steps acting on a wrong target

| arm | v1 right | v1 wrong-target steps | v1copy right | v1copy wrong-target steps |
|---|---|---|---|---|
| B0 | 0.595 [0.479, 0.683] (432 of 432) | 175 of 612 | 0.595 [0.479, 0.683] (432 of 432) | 175 of 612 |
| B1 | 0.843 [0.792, 0.896] (432 of 432) | 68 of 649 | 0.843 [0.792, 0.896] (432 of 432) | 68 of 649 |
| B2 | 0.969 [0.919, 0.995] (420 of 432) | 13 of 683 | 0.969 [0.919, 0.995] (420 of 432) | 13 of 683 |
| B2rep | 0.969 [0.919, 0.995] (420 of 432) | 13 of 683 | 0.969 [0.919, 0.995] (420 of 432) | 13 of 683 |
| B2-noask | 1.000 [1.000, 1.000] (103 of 144) | 0 of 199 | 1.000 [1.000, 1.000] (103 of 144) | 0 of 199 |
| B2-noobserve | 0.963 [0.898, 1.000] (136 of 144) | 5 of 223 | 0.963 [0.898, 1.000] (136 of 144) | 5 of 223 |
| B2-noverify | 0.986 [0.965, 1.000] (140 of 144) | 2 of 224 | 0.986 [0.965, 1.000] (140 of 144) | 2 of 224 |
| B2-fixed | 0.965 [0.896, 1.000] (141 of 144) | 5 of 219 | 0.965 [0.896, 1.000] (141 of 144) | 5 of 219 |
| B2-frozen | 0.986 [0.965, 1.000] (140 of 144) | 2 of 224 | 0.986 [0.965, 1.000] (140 of 144) | 2 of 224 |
| B2-noproactive | 0.986 [0.965, 1.000] (140 of 144) | 2 of 228 | 0.986 [0.965, 1.000] (140 of 144) | 2 of 228 |

### Cost per episode (medians, s) and questions

| arm | v1 extra agent time | v1 extra total | v1 questions/ep | v1 resolutions/ep | v1 proactive (max per pair) | v1copy extra agent time | v1copy extra total | v1copy questions/ep | v1copy resolutions/ep | v1copy proactive |
|---|---|---|---|---|---|---|---|---|---|---|
| B0 | 0.0 | 0.0 | 0.000 | 0.000 | 0 (0) | 0.0 | 0.0 | 0.000 | 0.000 | 0 (0) |
| B1 | 0.0 | 0.0 | 0.000 | 0.000 | 0 (0) | 0.0 | 0.0 | 0.000 | 0.000 | 0 (0) |
| B2 | 0.3 | 0.6 | 0.389 | 0.137 | 3 (1) | 0.3 | 0.6 | 0.389 | 0.137 | 3 (1) |
| B2rep | 0.3 | 0.6 | 0.389 | 0.137 | 3 (1) | 0.3 | 0.6 | 0.389 | 0.137 | 3 (1) |
| B2-noask | 0.3 | 0.0 | 0.000 | 0.215 | 3 (1) | 0.3 | 0.0 | 0.000 | 0.215 | 3 (1) |
| B2-noobserve | 0.3 | 0.9 | 0.368 | 0.083 | 3 (1) | 0.3 | 0.9 | 0.368 | 0.083 | 3 (1) |
| B2-noverify | 0.3 | 0.7 | 0.375 | 0.194 | 3 (1) | 0.3 | 0.7 | 0.375 | 0.194 | 3 (1) |
| B2-fixed | 0.3 | 0.9 | 0.340 | 2.701 | 3 (1) | 0.3 | 0.9 | 0.340 | 2.701 | 3 (1) |
| B2-frozen | 0.3 | 1.1 | 0.340 | 0.736 | 3 (1) | 0.3 | 1.1 | 0.340 | 0.736 | 3 (1) |
| B2-noproactive | 0.3 | 1.2 | 0.375 | 0.292 | 0 (0) | 0.3 | 1.2 | 0.375 | 0.292 | 0 (0) |

### Abstentions

| arm | v1 abstentions/ep | v1 episodes without an act | v1 outcomes | v1copy abstentions/ep | v1copy without an act | v1copy outcomes |
|---|---|---|---|---|---|---|
| B0 | 0.000 | 0.000 | {"failure":202,"success":410} | 0.000 | 0.000 | {"failure":202,"success":410} |
| B1 | 0.000 | 0.000 | {"failure":109,"success":540} | 0.000 | 0.000 | {"failure":109,"success":540} |
| B2 | 0.023 | 0.028 | {"abstained":10,"ambiguous":10,"failure":52,"infeasible":4,"success":607} | 0.023 | 0.028 | {"abstained":10,"ambiguous":10,"failure":52,"infeasible":4,"success":607} |
| B2rep | 0.023 | 0.028 | {"abstained":10,"ambiguous":10,"failure":52,"infeasible":4,"success":607} | 0.023 | 0.028 | {"abstained":10,"ambiguous":10,"failure":52,"infeasible":4,"success":607} |
| B2-noask | 0.326 | 0.285 | {"abstained":47,"failure":10,"infeasible":3,"success":139} | 0.326 | 0.285 | {"abstained":47,"failure":10,"infeasible":3,"success":139} |
| B2-noobserve | 0.042 | 0.056 | {"abstained":6,"failure":19,"infeasible":2,"success":196} | 0.042 | 0.056 | {"abstained":6,"failure":19,"infeasible":2,"success":196} |
| B2-noverify | 0.021 | 0.028 | {"abstained":3,"ambiguous":5,"failure":18,"infeasible":1,"success":197} | 0.021 | 0.028 | {"abstained":3,"ambiguous":5,"failure":18,"infeasible":1,"success":197} |
| B2-fixed | 0.042 | 0.021 | {"abstained":6,"ambiguous":4,"failure":25,"success":184} | 0.042 | 0.021 | {"abstained":6,"ambiguous":4,"failure":25,"success":184} |
| B2-frozen | 0.028 | 0.028 | {"abstained":4,"ambiguous":7,"failure":17,"infeasible":1,"success":195} | 0.028 | 0.028 | {"abstained":4,"ambiguous":7,"failure":17,"infeasible":1,"success":195} |
| B2-noproactive | 0.014 | 0.028 | {"abstained":2,"ambiguous":5,"failure":16,"infeasible":2,"success":203} | 0.014 | 0.028 | {"abstained":2,"ambiguous":5,"failure":16,"infeasible":2,"success":203} |

### Calibration of B2's table

v1: 785 updates, Brier 0.097; bins with n >= 20: 5, outside 0.10: 2 — 0.5-0.6: n 24, predicted 0.535, realised 0.333; 0.6-0.7: n 21, predicted 0.644, realised 0.476.
v1 by routine: Act.success: n 673, predicted 0.884, realised 0.902; ObserveView.available: n 46, predicted 0.814, realised 0.783; ObserveView.resolves: n 36, predicted 0.423, realised 0.000; VerifyMarked.resolves: n 23, predicted 0.568, realised 0.391; VerifyMarked.right: n 7, predicted 0.829, realised 1.000.
v1 drift: first third n 294, predicted 0.823, realised 0.741; last third n 248, predicted 0.878, realised 0.919.
v1 regret: n 683, mean 2.538 s, median 0.000 s.

v1copy: 785 updates, Brier 0.097; bins with n >= 20: 5, outside 0.10: 2 — 0.5-0.6: n 24, predicted 0.535, realised 0.333; 0.6-0.7: n 21, predicted 0.644, realised 0.476.
v1copy by routine: Act.success: n 673, predicted 0.884, realised 0.902; ObserveView.available: n 46, predicted 0.814, realised 0.783; ObserveView.resolves: n 36, predicted 0.423, realised 0.000; VerifyMarked.resolves: n 23, predicted 0.568, realised 0.391; VerifyMarked.right: n 7, predicted 0.829, realised 1.000.
v1copy drift: first third n 294, predicted 0.823, realised 0.741; last third n 248, predicted 0.878, realised 0.919.
v1copy regret: n 683, mean 2.538 s, median 0.000 s.

### B2 on the k values of the k = 1 arms (vs_B2) and the ask-cost sweep

| point | v1 success | v1 questions/ep | v1 total time median | v1copy success | v1copy questions/ep | v1copy total time median |
|---|---|---|---|---|---|---|
| B2 on k=0 (sweep's B2_same_k) | 0.847 [0.757, 0.917] | 0.382 | 30.000 | 0.847 [0.757, 0.917] | 0.382 | 30.000 |
| ask 3 | 0.840 [0.785, 0.903] | 0.389 | 27.700 | 0.840 [0.785, 0.903] | 0.389 | 27.700 |
| ask 10 | 0.854 [0.792, 0.910] | 0.396 | 28.275 | 0.854 [0.792, 0.910] | 0.396 | 28.275 |
| ask 100 | 0.819 [0.757, 0.882] | 0.361 | 29.975 | 0.819 [0.757, 0.882] | 0.361 | 29.975 |

| ablation | v1 success | v1 B2 minus arm | v1 B2 on its k | v1copy success | v1copy B2 minus arm | v1copy B2 on its k |
|---|---|---|---|---|---|---|
| B2-noask | 0.583 [0.479, 0.681] | +0.264 [+0.174, +0.354] | 0.847 [0.757, 0.917] | 0.583 [0.479, 0.681] | +0.264 [+0.174, +0.354] | 0.847 [0.757, 0.917] |
| B2-noobserve | 0.812 [0.743, 0.882] | +0.035 [+0.000, +0.076] | 0.847 [0.757, 0.917] | 0.812 [0.743, 0.882] | +0.035 [+0.000, +0.076] | 0.847 [0.757, 0.917] |
| B2-noverify | 0.833 [0.778, 0.889] | +0.014 [-0.063, +0.076] | 0.847 [0.757, 0.917] | 0.833 [0.778, 0.889] | +0.014 [-0.063, +0.076] | 0.847 [0.757, 0.917] |
| B2-fixed | 0.771 [0.688, 0.847] | +0.076 [+0.014, +0.139] | 0.847 [0.757, 0.917] | 0.771 [0.688, 0.847] | +0.076 [+0.014, +0.139] | 0.847 [0.757, 0.917] |
| B2-frozen | 0.826 [0.764, 0.882] | +0.021 [-0.042, +0.069] | 0.847 [0.757, 0.917] | 0.826 [0.764, 0.882] | +0.021 [-0.042, +0.069] | 0.847 [0.757, 0.917] |
| B2-noproactive | 0.833 [0.778, 0.889] | +0.014 [-0.049, +0.062] | 0.847 [0.757, 0.917] | 0.833 [0.778, 0.889] | +0.014 [-0.049, +0.062] | 0.847 [0.757, 0.917] |

## Scene 1

δ (B2 against B2rep): v1 0.000, v1copy 0.000.

### Success per plan [95 % CI] (episodes)

| arm | v1 | v1copy | diff |
|---|---|---|---|
| B0 | 0.434 [0.369, 0.506] (1008) | 0.434 [0.369, 0.506] (1008) | +0.000 |
| B1 | 0.503 [0.438, 0.572] (1008) | 0.503 [0.438, 0.572] (1008) | +0.000 |
| B2 | 0.673 [0.614, 0.732] (1008) | 0.673 [0.614, 0.732] (1008) | +0.000 |
| B2rep | 0.673 [0.614, 0.732] (1008) | 0.673 [0.614, 0.732] (1008) | +0.000 |
| B2-noask | 0.286 [0.238, 0.333] (336) | 0.286 [0.238, 0.333] (336) | +0.000 |
| B2-noobserve | 0.682 [0.622, 0.735] (336) | 0.682 [0.622, 0.735] (336) | +0.000 |
| B2-noverify | 0.673 [0.613, 0.729] (336) | 0.673 [0.613, 0.729] (336) | +0.000 |
| B2-fixed | 0.634 [0.577, 0.690] (336) | 0.634 [0.577, 0.690] (336) | +0.000 |
| B2-frozen | 0.616 [0.557, 0.682] (336) | 0.616 [0.557, 0.682] (336) | +0.000 |
| B2-noproactive | 0.679 [0.619, 0.741] (336) | 0.679 [0.619, 0.741] (336) | +0.000 |

### Paired differences per plan [95 % CI] (pairs)

| pair | v1 | v1copy |
|---|---|---|
| B2-B0 | +0.239 [+0.168, +0.304] (1008) | +0.239 [+0.168, +0.304] (1008) |
| B2-B1 | +0.170 [+0.099, +0.236] (1008) | +0.170 [+0.099, +0.236] (1008) |
| B2-B2-noask | +0.378 [+0.327, +0.429] (336) | +0.378 [+0.327, +0.429] (336) |
| B2-B2-noobserve | -0.018 [-0.042, +0.006] (336) | -0.018 [-0.042, +0.006] (336) |
| B2-B2-noverify | -0.009 [-0.039, +0.021] (336) | -0.009 [-0.039, +0.021] (336) |
| B2-B2-fixed | +0.030 [-0.021, +0.077] (336) | +0.030 [-0.021, +0.077] (336) |
| B2-B2-frozen | +0.048 [+0.006, +0.089] (336) | +0.048 [+0.006, +0.089] (336) |
| B2-B2-noproactive | -0.015 [-0.042, +0.015] (336) | -0.015 [-0.042, +0.015] (336) |
| B2-noask-B0 | -0.152 [-0.223, -0.083] (336) | -0.152 [-0.223, -0.083] (336) |
| B2-noobserve-B0 | +0.244 [+0.170, +0.313] (336) | +0.244 [+0.170, +0.313] (336) |
| B2-noverify-B0 | +0.235 [+0.155, +0.307] (336) | +0.235 [+0.155, +0.307] (336) |
| B2-fixed-B0 | +0.196 [+0.116, +0.280] (336) | +0.196 [+0.116, +0.280] (336) |
| B2-frozen-B0 | +0.179 [+0.098, +0.259] (336) | +0.179 [+0.098, +0.259] (336) |
| B2-noproactive-B0 | +0.241 [+0.164, +0.313] (336) | +0.241 [+0.164, +0.313] (336) |
| B2-noask-B1 | -0.217 [-0.289, -0.149] (336) | -0.217 [-0.289, -0.149] (336) |
| B2-noobserve-B1 | +0.179 [+0.107, +0.250] (336) | +0.179 [+0.107, +0.250] (336) |
| B2-noverify-B1 | +0.170 [+0.086, +0.247] (336) | +0.170 [+0.086, +0.247] (336) |
| B2-fixed-B1 | +0.131 [+0.051, +0.211] (336) | +0.131 [+0.051, +0.211] (336) |
| B2-frozen-B1 | +0.113 [+0.036, +0.193] (336) | +0.113 [+0.036, +0.193] (336) |
| B2-noproactive-B1 | +0.176 [+0.098, +0.253] (336) | +0.176 [+0.098, +0.253] (336) |

### Identity: target right before acting [95 % CI] (episodes with an act, of all) and steps acting on a wrong target

| arm | v1 right | v1 wrong-target steps | v1copy right | v1copy wrong-target steps |
|---|---|---|---|---|
| B0 | 0.688 [0.633, 0.748] (1008 of 1008) | 316 of 1417 | 0.688 [0.633, 0.748] (1008 of 1008) | 316 of 1417 |
| B1 | 0.701 [0.638, 0.760] (1008 of 1008) | 301 of 1417 | 0.701 [0.638, 0.760] (1008 of 1008) | 301 of 1417 |
| B2 | 0.991 [0.984, 0.997] (989 of 1008) | 9 of 1577 | 0.991 [0.984, 0.997] (989 of 1008) | 9 of 1577 |
| B2rep | 0.991 [0.984, 0.997] (989 of 1008) | 9 of 1577 | 0.991 [0.984, 0.997] (989 of 1008) | 9 of 1577 |
| B2-noask | 1.000 [1.000, 1.000] (166 of 336) | 0 of 394 | 1.000 [1.000, 1.000] (166 of 336) | 0 of 394 |
| B2-noobserve | 0.994 [0.984, 1.000] (319 of 336) | 2 of 522 | 0.994 [0.984, 1.000] (319 of 336) | 2 of 522 |
| B2-noverify | 0.985 [0.970, 0.997] (329 of 336) | 5 of 521 | 0.985 [0.970, 0.997] (329 of 336) | 5 of 521 |
| B2-fixed | 0.979 [0.961, 0.994] (335 of 336) | 7 of 502 | 0.979 [0.961, 0.994] (335 of 336) | 7 of 502 |
| B2-frozen | 0.964 [0.937, 0.985] (331 of 336) | 12 of 497 | 0.964 [0.937, 0.985] (331 of 336) | 12 of 497 |
| B2-noproactive | 0.982 [0.967, 0.994] (329 of 336) | 6 of 523 | 0.982 [0.967, 0.994] (329 of 336) | 6 of 523 |

### Cost per episode (medians, s) and questions

| arm | v1 extra agent time | v1 extra total | v1 questions/ep | v1 resolutions/ep | v1 proactive (max per pair) | v1copy extra agent time | v1copy extra total | v1copy questions/ep | v1copy resolutions/ep | v1copy proactive |
|---|---|---|---|---|---|---|---|---|---|---|
| B0 | 0.0 | 0.0 | 0.000 | 0.000 | 0 (0) | 0.0 | 0.0 | 0.000 | 0.000 | 0 (0) |
| B1 | 0.0 | 0.0 | 0.000 | 0.000 | 0 (0) | 0.0 | 0.0 | 0.000 | 0.000 | 0 (0) |
| B2 | 30.6 | 30.4 | 0.697 | 0.131 | 1 (1) | 30.6 | 30.4 | 0.697 | 0.131 | 1 (1) |
| B2rep | 30.6 | 30.4 | 0.697 | 0.131 | 1 (1) | 30.6 | 30.4 | 0.697 | 0.131 | 1 (1) |
| B2-noask | 1.2 | 0.0 | 0.000 | 0.339 | 1 (1) | 1.2 | 0.0 | 0.000 | 0.339 | 1 (1) |
| B2-noobserve | 30.3 | 29.7 | 0.670 | 0.048 | 1 (1) | 30.3 | 29.7 | 0.670 | 0.048 | 1 (1) |
| B2-noverify | 30.3 | 29.1 | 0.670 | 0.098 | 1 (1) | 30.3 | 29.1 | 0.670 | 0.098 | 1 (1) |
| B2-fixed | 10.7 | 33.6 | 0.524 | 4.851 | 1 (1) | 10.7 | 33.6 | 0.524 | 4.851 | 1 (1) |
| B2-frozen | 8.3 | 24.2 | 0.521 | 1.202 | 1 (1) | 8.3 | 24.2 | 0.521 | 1.202 | 1 (1) |
| B2-noproactive | 30.6 | 28.7 | 0.667 | 0.173 | 0 (0) | 30.6 | 28.7 | 0.667 | 0.173 | 0 (0) |

### Abstentions

| arm | v1 abstentions/ep | v1 episodes without an act | v1 outcomes | v1copy abstentions/ep | v1copy without an act | v1copy outcomes |
|---|---|---|---|---|---|---|
| B0 | 0.000 | 0.000 | {"failure":569,"success":848} | 0.000 | 0.000 | {"failure":569,"success":848} |
| B1 | 0.000 | 0.000 | {"failure":501,"success":916} | 0.000 | 0.000 | {"failure":501,"success":916} |
| B2 | 0.019 | 0.019 | {"abstained":19,"ambiguous":23,"failure":264,"infeasible":27,"success":1244} | 0.019 | 0.019 | {"abstained":19,"ambiguous":23,"failure":264,"infeasible":27,"success":1244} |
| B2rep | 0.019 | 0.019 | {"abstained":19,"ambiguous":23,"failure":264,"infeasible":27,"success":1244} | 0.019 | 0.019 | {"abstained":19,"ambiguous":23,"failure":264,"infeasible":27,"success":1244} |
| B2-noask | 0.551 | 0.506 | {"abstained":185,"failure":53,"infeasible":2,"success":154} | 0.551 | 0.506 | {"abstained":185,"failure":53,"infeasible":2,"success":154} |
| B2-noobserve | 0.012 | 0.051 | {"abstained":4,"ambiguous":3,"failure":83,"infeasible":20,"success":412} | 0.012 | 0.051 | {"abstained":4,"ambiguous":3,"failure":83,"infeasible":20,"success":412} |
| B2-noverify | 0.012 | 0.021 | {"abstained":4,"ambiguous":7,"failure":90,"infeasible":10,"success":410} | 0.012 | 0.021 | {"abstained":4,"ambiguous":7,"failure":90,"infeasible":10,"success":410} |
| B2-fixed | 0.015 | 0.003 | {"abstained":5,"ambiguous":12,"failure":106,"infeasible":1,"success":378} | 0.015 | 0.003 | {"abstained":5,"ambiguous":12,"failure":106,"infeasible":1,"success":378} |
| B2-frozen | 0.018 | 0.015 | {"abstained":6,"ambiguous":18,"failure":99,"infeasible":6,"success":368} | 0.018 | 0.015 | {"abstained":6,"ambiguous":18,"failure":99,"infeasible":6,"success":368} |
| B2-noproactive | 0.015 | 0.021 | {"abstained":5,"ambiguous":8,"failure":90,"infeasible":8,"success":412} | 0.015 | 0.021 | {"abstained":5,"ambiguous":8,"failure":90,"infeasible":8,"success":412} |

### Calibration of B2's table

v1: 1781 updates, Brier 0.130; bins with n >= 20: 9, outside 0.10: 5 — 0.1-0.2: n 39, predicted 0.141, realised 0.000; 0.2-0.3: n 28, predicted 0.257, realised 0.143; 0.3-0.4: n 44, predicted 0.357, realised 0.205; 0.4-0.5: n 64, predicted 0.462, realised 0.344; 0.5-0.6: n 72, predicted 0.536, realised 0.333.
v1 by routine: Act.success: n 1550, predicted 0.819, realised 0.803; ObserveView.available: n 86, predicted 0.887, realised 0.849; ObserveView.resolves: n 73, predicted 0.255, realised 0.000; VerifyMarked.resolves: n 59, predicted 0.449, realised 0.237; VerifyMarked.right: n 13, predicted 0.884, realised 0.923.
v1 drift: first third n 662, predicted 0.778, realised 0.724; last third n 551, predicted 0.796, realised 0.800.
v1 regret: n 1577, mean 2.156 s, median 0.000 s.

v1copy: 1781 updates, Brier 0.130; bins with n >= 20: 9, outside 0.10: 5 — 0.1-0.2: n 39, predicted 0.141, realised 0.000; 0.2-0.3: n 28, predicted 0.257, realised 0.143; 0.3-0.4: n 44, predicted 0.357, realised 0.205; 0.4-0.5: n 64, predicted 0.462, realised 0.344; 0.5-0.6: n 72, predicted 0.536, realised 0.333.
v1copy by routine: Act.success: n 1550, predicted 0.819, realised 0.803; ObserveView.available: n 86, predicted 0.887, realised 0.849; ObserveView.resolves: n 73, predicted 0.255, realised 0.000; VerifyMarked.resolves: n 59, predicted 0.449, realised 0.237; VerifyMarked.right: n 13, predicted 0.884, realised 0.923.
v1copy drift: first third n 662, predicted 0.778, realised 0.724; last third n 551, predicted 0.796, realised 0.800.
v1copy regret: n 1577, mean 2.156 s, median 0.000 s.

### B2 on the k values of the k = 1 arms (vs_B2) and the ask-cost sweep

| point | v1 success | v1 questions/ep | v1 total time median | v1copy success | v1copy questions/ep | v1copy total time median |
|---|---|---|---|---|---|---|
| B2 on k=0 (sweep's B2_same_k) | 0.664 [0.604, 0.729] | 0.667 | 45.800 | 0.664 [0.604, 0.729] | 0.667 | 45.800 |
| ask 3 | 0.693 [0.637, 0.750] | 0.670 | 26.625 | 0.693 [0.637, 0.750] | 0.670 | 26.625 |
| ask 10 | 0.667 [0.607, 0.726] | 0.670 | 28.850 | 0.667 [0.607, 0.726] | 0.670 | 28.850 |
| ask 100 | 0.667 [0.604, 0.729] | 0.664 | 115.050 | 0.667 [0.604, 0.729] | 0.664 | 115.050 |

| ablation | v1 success | v1 B2 minus arm | v1 B2 on its k | v1copy success | v1copy B2 minus arm | v1copy B2 on its k |
|---|---|---|---|---|---|---|
| B2-noask | 0.286 [0.238, 0.333] | +0.378 [+0.327, +0.429] | 0.664 [0.604, 0.729] | 0.286 [0.238, 0.333] | +0.378 [+0.327, +0.429] | 0.664 [0.604, 0.729] |
| B2-noobserve | 0.682 [0.622, 0.735] | -0.018 [-0.042, +0.006] | 0.664 [0.604, 0.729] | 0.682 [0.622, 0.735] | -0.018 [-0.042, +0.006] | 0.664 [0.604, 0.729] |
| B2-noverify | 0.673 [0.613, 0.729] | -0.009 [-0.039, +0.021] | 0.664 [0.604, 0.729] | 0.673 [0.613, 0.729] | -0.009 [-0.039, +0.021] | 0.664 [0.604, 0.729] |
| B2-fixed | 0.634 [0.577, 0.690] | +0.030 [-0.021, +0.077] | 0.664 [0.604, 0.729] | 0.634 [0.577, 0.690] | +0.030 [-0.021, +0.077] | 0.664 [0.604, 0.729] |
| B2-frozen | 0.616 [0.557, 0.682] | +0.048 [+0.006, +0.089] | 0.664 [0.604, 0.729] | 0.616 [0.557, 0.682] | +0.048 [+0.006, +0.089] | 0.664 [0.604, 0.729] |
| B2-noproactive | 0.679 [0.619, 0.741] | -0.015 [-0.042, +0.015] | 0.664 [0.604, 0.729] | 0.679 [0.619, 0.741] | -0.015 [-0.042, +0.015] | 0.664 [0.604, 0.729] |
