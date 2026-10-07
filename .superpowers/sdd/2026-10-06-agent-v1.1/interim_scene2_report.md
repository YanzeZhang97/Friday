# Agent v1 evaluation report

## Gates

| gate | verdict | per scene |
|---|---|---|
| E-1 | None | {"scene2": true} |
| E-2 | True | {"scene2": true} |
| E-3 | True | {"scene2": true} |
| E-4 | False | {"scene2": false} |
| E-5 | False | {"scene2": false} |

E-1 needs both declared scenes (scene1, scene2): None means one is missing (reported, not passed).

## scene2

Noise floor δ (two B2 runs): 0.000

| arm | success per plan | target right before act (per plan) | acted on wrong (steps) | time per episode, total / agent (s) | extra over B1, agent / total (s) | questions per episode | proactive (pairs) |
|---|---|---|---|---|---|---|---|
| B0 | 0.532 [0.426, 0.620] (n=432) | 0.595 [0.479, 0.683] (n=432) | 175 of 612 | 15.3 / 0.0 | 0.0 / 0.0 | 0.00 | 0 (max 0 per pair) |
| B1 | 0.743 [0.687, 0.810] (n=432) | 0.843 [0.792, 0.896] (n=432) | 68 of 649 | 16.5 / 0.0 | 0.0 / 0.0 | 0.00 | 0 (max 0 per pair) |
| B2 | 0.856 [0.799, 0.905] (n=432) | 0.998 [0.993, 1.000] (n=418) | 1 of 686 | 30.2 / 0.3 | 0.3 / 0.8 | 0.38 | 3 (max 1 per pair) |
| B2rep | 0.856 [0.799, 0.905] (n=432) | 0.998 [0.993, 1.000] (n=418) | 1 of 686 | 30.2 / 0.3 | 0.3 / 0.8 | 0.38 | 3 (max 1 per pair) |
| B2-noask | 0.583 [0.479, 0.681] (n=144) | 1.000 [1.000, 1.000] (n=103) | 0 of 199 | 15.3 / 0.3 | 0.3 / 0.0 | 0.00 | 3 (max 1 per pair) |
| B2-noobserve | 0.833 [0.778, 0.889] (n=144) | 1.000 [1.000, 1.000] (n=136) | 0 of 223 | 30.0 / 0.3 | 0.3 / 0.7 | 0.38 | 3 (max 1 per pair) |
| B2-noverify | 0.819 [0.764, 0.875] (n=144) | 1.000 [1.000, 1.000] (n=139) | 0 of 224 | 29.9 / 0.3 | 0.3 / 1.1 | 0.37 | 3 (max 1 per pair) |
| B2-fixed | 0.785 [0.715, 0.854] (n=144) | 1.000 [1.000, 1.000] (n=141) | 0 of 219 | 30.0 / 0.3 | 0.3 / 0.9 | 0.34 | 3 (max 1 per pair) |
| B2-frozen | 0.819 [0.764, 0.875] (n=144) | 0.993 [0.979, 1.000] (n=141) | 1 of 224 | 29.9 / 0.3 | 0.3 / 1.1 | 0.33 | 3 (max 1 per pair) |
| B2-noproactive | 0.847 [0.792, 0.903] (n=144) | 1.000 [1.000, 1.000] (n=139) | 0 of 228 | 30.1 / 0.3 | 0.3 / 0.8 | 0.35 | 0 (max 0 per pair) |

| arm | plans with an executed act (E-2 denominator) | abstentions per episode | episodes without an act | agent outcomes (steps) |
|---|---|---|---|---|
| B0 | 432 of 432 | 0.00 | 0.00 | {"failure": 202, "success": 410} |
| B1 | 432 of 432 | 0.00 | 0.00 | {"failure": 109, "success": 540} |
| B2 | 418 of 432 | 0.02 | 0.03 | {"abstained": 10, "ambiguous": 3, "failure": 43, "infeasible": 5, "success": 625} |
| B2rep | 418 of 432 | 0.02 | 0.03 | {"abstained": 10, "ambiguous": 3, "failure": 43, "infeasible": 5, "success": 625} |
| B2-noask | 103 of 144 | 0.33 | 0.28 | {"abstained": 47, "failure": 10, "infeasible": 3, "success": 139} |
| B2-noobserve | 136 of 144 | 0.04 | 0.06 | {"abstained": 6, "ambiguous": 4, "failure": 15, "infeasible": 2, "success": 196} |
| B2-noverify | 139 of 144 | 0.03 | 0.03 | {"abstained": 4, "ambiguous": 1, "failure": 17, "infeasible": 2, "success": 200} |
| B2-fixed | 141 of 144 | 0.03 | 0.02 | {"abstained": 5, "ambiguous": 4, "failure": 22, "infeasible": 1, "success": 187} |
| B2-frozen | 141 of 144 | 0.03 | 0.02 | {"abstained": 4, "ambiguous": 3, "failure": 17, "success": 200} |
| B2-noproactive | 139 of 144 | 0.02 | 0.03 | {"abstained": 3, "ambiguous": 1, "failure": 13, "infeasible": 3, "success": 208} |

| paired difference | value |
|---|---|
| B2-B0 | 0.324 [0.236, 0.433] (n=432) |
| B2-B1 | 0.113 [0.067, 0.153] (n=432) |
| B2-noask-B0 | 0.042 [-0.083, 0.188] (n=144) |
| B2-noask-B1 | -0.181 [-0.271, -0.083] (n=144) |
| B2-B2-noask | 0.278 [0.167, 0.389] (n=144) |
| B2-noobserve-B0 | 0.292 [0.201, 0.403] (n=144) |
| B2-noobserve-B1 | 0.069 [-0.000, 0.146] (n=144) |
| B2-B2-noobserve | 0.028 [-0.028, 0.076] (n=144) |
| B2-noverify-B0 | 0.278 [0.167, 0.410] (n=144) |
| B2-noverify-B1 | 0.056 [-0.007, 0.118] (n=144) |
| B2-B2-noverify | 0.042 [-0.007, 0.090] (n=144) |
| B2-fixed-B0 | 0.243 [0.139, 0.361] (n=144) |
| B2-fixed-B1 | 0.021 [-0.056, 0.090] (n=144) |
| B2-B2-fixed | 0.076 [0.014, 0.139] (n=144) |
| B2-frozen-B0 | 0.278 [0.174, 0.396] (n=144) |
| B2-frozen-B1 | 0.056 [-0.014, 0.118] (n=144) |
| B2-B2-frozen | 0.042 [-0.007, 0.090] (n=144) |
| B2-noproactive-B0 | 0.306 [0.208, 0.424] (n=144) |
| B2-noproactive-B1 | 0.083 [0.028, 0.139] (n=144) |
| B2-B2-noproactive | 0.014 [-0.028, 0.056] (n=144) |

| arm | its k | B2 on those k: success | B2 on those k: time per episode (s) |
|---|---|---|---|
| B0 | [0, 1, 2] | 0.856 [0.799, 0.905] (n=432) | 30.2 |
| B1 | [0, 1, 2] | 0.856 [0.799, 0.905] (n=432) | 30.2 |
| B2rep | [0, 1, 2] | 0.856 [0.799, 0.905] (n=432) | 30.2 |
| B2-noask | [0] | 0.861 [0.799, 0.917] (n=144) | 30.2 |
| B2-noobserve | [0] | 0.861 [0.799, 0.917] (n=144) | 30.2 |
| B2-noverify | [0] | 0.861 [0.799, 0.917] (n=144) | 30.2 |
| B2-fixed | [0] | 0.861 [0.799, 0.917] (n=144) | 30.2 |
| B2-frozen | [0] | 0.861 [0.799, 0.917] (n=144) | 30.2 |
| B2-noproactive | [0] | 0.861 [0.799, 0.917] (n=144) | 30.2 |

Calibration (B2): Brier 0.098, n = 869

| bin | n | predicted | realised |
|---|---|---|---|
| 0.4-0.5 | 40 | 0.450 | 0.450 |
| 0.5-0.6 | 26 | 0.533 | 0.231 |
| 0.6-0.7 | 17 | 0.630 | 0.294 |
| 0.7-0.8 | 106 | 0.759 | 0.774 |
| 0.8-0.9 | 250 | 0.864 | 0.868 |
| 0.9-1.0 | 430 | 0.938 | 0.963 |

Regret (B2; a lower bound where a tried routine landed right, else the spent cost): mean 2.90 s over 686 steps

| arm | success, all states (cold) | success without the first state (warm) | agent time per episode, cold / warm (s) |
|---|---|---|---|
| B0 | 0.532 [0.426, 0.620] (n=432) | 0.536 [0.429, 0.625] (n=429) | 0.0 / 0.0 |
| B1 | 0.743 [0.687, 0.810] (n=432) | 0.748 [0.690, 0.815] (n=429) | 0.0 / 0.0 |
| B2 | 0.856 [0.799, 0.905] (n=432) | 0.862 [0.810, 0.909] (n=429) | 0.3 / 0.3 |
| B2rep | 0.856 [0.799, 0.905] (n=432) | 0.862 [0.810, 0.909] (n=429) | 0.3 / 0.3 |
| B2-noask | 0.583 [0.479, 0.681] (n=144) | 0.589 [0.486, 0.688] (n=141) | 0.3 / 0.3 |
| B2-noobserve | 0.833 [0.778, 0.889] (n=144) | 0.837 [0.778, 0.894] (n=141) | 0.3 / 0.3 |
| B2-noverify | 0.819 [0.764, 0.875] (n=144) | 0.823 [0.764, 0.879] (n=141) | 0.3 / 0.3 |
| B2-fixed | 0.785 [0.715, 0.854] (n=144) | 0.787 [0.715, 0.855] (n=141) | 0.3 / 0.3 |
| B2-frozen | 0.819 [0.764, 0.875] (n=144) | 0.823 [0.764, 0.879] (n=141) | 0.3 / 0.3 |
| B2-noproactive | 0.847 [0.792, 0.903] (n=144) | 0.851 [0.794, 0.903] (n=141) | 0.3 / 0.3 |

## Ask-cost sensitivity

```
{
 "scene2": {
  "3": {
   "k": [
    0
   ],
   "success": {
    "point": 0.8611111111111112,
    "ci": [
     0.7986111111111112,
     0.9166666666666666
    ],
    "n": 144
   },
   "cost": {
    "time_per_episode_median_s": 27.875,
    "agent_time_per_episode_median_s": 0.3,
    "questions_per_state": 0.3958333333333333,
    "proactive_questions": 3,
    "proactive_max_per_pair": 1,
    "resolution_actions_per_state": 0.0763888888888889
   }
  },
  "10": {
   "k": [
    0
   ],
   "success": {
    "point": 0.8888888888888888,
    "ci": [
     0.8333333333333334,
     0.9375
    ],
    "n": 144
   },
   "cost": {
    "time_per_episode_median_s": 29.025000000000002,
    "agent_time_per_episode_median_s": 0.3,
    "questions_per_state": 0.3958333333333333,
    "proactive_questions": 3,
    "proactive_max_per_pair": 1,
    "resolution_actions_per_state": 0.18055555555555555
   }
  },
  "100": {
   "k": [
    0
   ],
   "success": {
    "point": 0.8263888888888888,
    "ci": [
     0.7638888888888888,
     0.8888888888888888
    ],
    "n": 144
   },
   "cost": {
    "time_per_episode_median_s": 29.85,
    "agent_time_per_episode_median_s": 0.3,
    "questions_per_state": 0.3472222222222222,
    "proactive_questions": 3,
    "proactive_max_per_pair": 1,
    "resolution_actions_per_state": 0.3958333333333333
   }
  },
  "B2_same_k": {
   "k": [
    0
   ],
   "ask_cost": 30.0,
   "success": {
    "point": 0.8611111111111112,
    "ci": [
     0.7986111111111112,
     0.9166666666666666
    ],
    "n": 144
   },
   "cost": {
    "time_per_episode_median_s": 30.174999999999997,
    "agent_time_per_episode_median_s": 0.3,
    "questions_per_state": 0.375,
    "proactive_questions": 0,
    "proactive_max_per_pair": 0,
    "resolution_actions_per_state": 0.1111111111111111
   }
  }
 }
}
```