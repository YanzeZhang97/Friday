# Real-perception regime (P): predeclaration

Frozen 2026-09-26 before the Stage A sweep was analysed (a two-state smoke run of the measurement script had been inspected for schema only). Design: [2026-09-26-real-perception-regime-design.md](superpowers/specs/2026-09-26-real-perception-regime-design.md). Code: `pilot/cap_pilot/perception.py`, `perception_measure.py`, `perception_stats.py`, `pilot/scripts/measure_perception.py`, `analyze_perception.py`, `compare_runs.py`, and the `--perception` flags of `run_transfer.py`.

## What is measured

The agent's estimator is ASPIRE's `get_object_pose` pipeline reproduced in-process: SAM3 text-prompt masks (`cream cheese box`, `alphabet soup`, `tomato sauce`) at 800x512 from the `agentview` and `robot0_eye_in_hand` cameras, depth deprojection, ASPIRE's two-view merge rule (union when any agent point lies within 1 cm of a wrist point, else the higher-score view), DBSCAN (eps 5 mm, min 10), 0.1 mm jitter, statistical outlier removal (20, 2.0), open3d oriented bounding box; position = box centre. Deviations from ASPIRE's code: no Molmo request (the fallback path is what runs on this machine), 1:1 deprojection, KD-tree nearest distance, seeded jitter, fast failure when the server is down.

Stage A: the 336 pilot states of `outputs/pilot/transfer_v2` (112 layouts x 3 perturbations, the runs' own jitter), robot at the perturbed home configuration; per working object the views `multiview`, `agentview`, `wrist` (all at home, sharing the same SAM3 masks), `oracle_multiview` (truth masks, isolating the geometric part of the error), and `closeup` (wrist camera with the hand top-down 0.20 m above the table over the object, one SAM3 call; `T_look = 2 * max_j |q_look - q_home| / 0.8 s`). Occlusion truth per object and camera from segmentation renders with the other working objects sunk below the table. A gross error is `err_norm > 30 mm`.

## Stage A verdict rules

- P-a (bias): for at least one object the multiview bias CI (parent-level bootstrap over non-gross estimates) excludes zero on x or y and `|bias| >= 0.5 * sigma_resid`.
- P-a' (self-diagnosis): pooled multiview gross rate >= 5% and at least one agent-visible self-signal (`p_extent_ratio`, `p_score_agent`, `p_score_wrist`, `p_score_gap`, `p_n_points`) has AUC >= 0.8 for gross errors.
- P-b (occlusion): Spearman(occluded fraction in agentview, err_norm) >= 0.3, or the gross rate in the most-occluded tercile is >= 5% and at least twice the least-occluded tercile's.
- P-c (lever): paired per (state, object), close-up vs home multiview: the gross rate at least halves or the median error falls by at least 30%, and median `T_look <= 4 s`.
- Also reported: cross-object correlation of bias-removed errors, the variance explained by a per-object constant bias, the pooled residual sigma (U-equivalence) and the fraction of estimates whose error exceeds half the grasp slack (cans 8.5 mm, cheese 18.5 mm).

## Stage B protocol and verdict rules

Runs `outputs/pilot/p_raw` (estimator as is, `multiview`, fallback chain multiview -> agentview -> wrist -> previous estimate; an unresolvable initial estimate marks the plan evaluation `perception_failed` and excludes it) and `outputs/pilot/p_corr` (the same with the per-object multiview non-gross mean error of Stage A subtracted from the estimates: a privileged learner, the upper bound on the value of the learnable bias). Same layouts, splits, perturbations, three plans and executor M-v2 as regime U. Analysis with `analyze_uncertainty.py --sigma <Stage A pooled sigma>`.

- U-a to U-d: unchanged from the regime U predeclaration.
- P-d: on held-out positive-verdict calls, the calibration table over (slack/sigma, `p_extent_ratio` tercile, `p_score_agent` tercile) beats the regime U table over (m_obs/sigma, slack/sigma) in Brier, paired parent bootstrap CI of the difference excluding zero.
- P-e: `p_corr` minus `p_raw` mean success over matched (layout, k, plan) evaluations > 0 with a parent bootstrap CI excluding zero.

## Addendum (2026-09-26, before any Stage B data)

Re-running the extended analysis on the regime U10 run showed that a slack-only table already beats the (m_obs/sigma, slack/sigma) table in Brier (0.0861 vs 0.0888, paired CI excluding zero): the m_obs dimension adds noise. P-d as declared above could therefore hold by dropping m alone. The stricter comparison, s + self-signals against s only, is added and is the one that counts for the verdict; the declared comparison is still reported.

## Addendum 2 (2026-09-26, after inspecting 28 of the 336 Stage A states)

The P-c rule as written accepts a close-up that lowers the median error while raising the gross-error rate. On the first 28 states the close-up view raised the cans' gross rate from 0.15 to 0.49 and still satisfied the median criterion. P-c now additionally requires that the paired gross rate does not increase (`gross_close <= gross_home`). This amendment was made after seeing partial data and is disclosed as such.
