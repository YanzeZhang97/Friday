# Amodal corrector learned from interaction: design

Status: design for the experiment that verifies the "code writes the structure, interaction fills the values" claim on bias 1 of the real-perception regime ([capability-perception-results.md](../../capability-perception-results.md)): the 12 mm offset toward the camera of upright objects, present with perfect masks and absent for the flat cheese box. Written 2026-09-27 after one throwaway probe of the contact signal. Sub-project A of two: this document covers learning inside the existing three-object scene. Cross-object validation (held-out shapes, zero-shot and few-shot) is sub-project B and gets its own design once A's results say which structure to freeze.

## 1. Decisions

| Question | Decision | Why |
| --- | --- | --- |
| Perception | ASPIRE's SAM3 multiview estimator as in regime P (`PoseEstimator`, `p_raw` pipeline), identity errors included | The general agent faces the mixed error; the correction must learn under it. Identity errors do not poison the signal: a contact measures the residual of whatever object was grasped, whose estimate has the same amodal bias; a merged two-object box closes on nothing and yields no observation |
| Structure under test | `c_corr = c_raw - k(key) * D * d`, with `d` the horizontal unit vector from the estimated centre toward the camera that produced the cloud, `D` the cloud's extent along `d`, `k` dimensionless, `key = (hd_bin, elev_bin)` from `hd = H / D` (visible height over depth extent) and the camera elevation | The bias direction is always toward the camera (Stage A), its size scales with the depth extent and the mechanism (visible front face vs top) depends on `H/D` and elevation, not on object identity |
| Bins | `hd` edges (0.6, 2.0): flat / medium / tall; elevation edges (50, 70) degrees: low / mid / high. In this scene: cheese (hd 0.2-0.4) and cans (1.2) fall in different `hd` bins, both in the low elevation bin from the agentview camera; a wrist-only estimate (rare fallback) falls in the high bin | Two bins are populated here; the edges are fixed before the data and are the same ones sub-project B will test |
| Three structures | `binned` (k per key, the main condition), `global` (one k for everything, ablation: expected to harm the object whose k differs), `param` (`k = a + b * hd`, ridge least squares, the hypothesis sub-project B needs for extrapolation) | Same class, one `structure` argument |
| Learning signal | Agent-observable only: (1) during a slowed closing (60 control steps, 1.33 mm of finger travel per step), the first control step at which each finger pad reports contact and the pad's inner-face position then (robot FK), the final pad gap, and whether a pad was already in contact when closing started; (2) whether the finger gap stays open after the lift (the object is still held). Nothing about the object's true pose | Probe: the contact-derived centre recovers a known offset within 1 mm when both fingers close cleanly and within 2-2.5 mm when one finger lands on the can's rim first |
| Contact-derived centre | `c_contact . u = face_first . u - sign_first * gap_final / 2`, `u` the closing axis (from pad 2 to pad 1), `face_first` the inner face of the first pad to touch, `sign_first = +1` for pad 1. Valid whether or not the first finger pushes the object before the second touches (the first face position is measured before any push; the final gap is the object's width) | Derivation in Section 4; the probe confirmed both regimes |
| Observation of k | `k_obs = -((c_contact - c_raw) . u) / (D * (d . u))`, clipped to [-0.5, 1.0]; skipped when `|d . u| < 0.5` (the closing axis carries too little of the bias), when the final gap is below 4 mm (nothing between the fingers), or when the gap differs from the estimate's own extent along `u` by more than 20 mm (a different object, or two) | Gates use only agent-visible quantities |
| Update rule (contact signal) | Per key, the median of all its clipped observations; `k = 0` with no observation. `param`: ridge regression of `k_obs` on `(1, hd)` with prior weight 1 on both coefficients, prediction clipped to [0, 1] | Median is robust to the residual identity errors; the number of observations per key is small (at most a few hundred) |
| Binary-signal ablation | `bandit`: Thompson sampling over arms `k in {0, 0.1, 0.2, 0.3, 0.4}` per key with Beta(1, 1) priors; reward = held after lift; the arm used for a call is the one whose sampled mean is highest; the reported `k` is the arm with the highest posterior mean | Quantifies what the contact timing is worth |
| Floor and ceiling | `o_none` (corrector absent, k = 0) and `o_priv` (Stage A's per-object bias subtracted, the privileged constant of `p_corr`), both re-run with the slowed closing so every comparison is paired on an identical executor; `p_raw` (0.190) and `p_corr` (0.430) stay as the reference that the slowed closing changes nothing material | The closing change touches every grasp; a paired design needs it on both ends |
| Sequence | The 336 pilot states (112 `transfer_v2` layouts x 3 perturbations), one process, a fixed random order per seed, the three plans per state as in P. `est0` is corrected once per state with the k at the state's start; later calls get a fresh estimate corrected with the current k; the corrector updates after every executed grasp | Online learning with the same 1008 plan evaluations as `p_raw` / `p_corr` |
| Orderings | `binned` with seeds 0, 1, 2; every other condition with seed 0 | Learning-curve variance across orders is reported for the main condition |
| Truth | Only in evaluation: true residuals before and after correction, the truth `k` per key (median over non-gross estimates of `(c_raw - c_true) . d / D`), whether the grasp closed on the intended object (contact body), whether the corrected estimate is within half the grasp slack. Guarded in code: the corrector's update methods accept only dataclasses whose field names carry no `true`, `truth` or `err` | Same discipline as `FORBIDDEN_FEATURE_NAMES` |

## 2. Scope

In: the executor's contact-logging slowed closing; `ObjectEstimate` carrying the cleaned cloud and the camera position; the pure `AmodalCorrector` with three structures and two signals; harness integration (correction at estimate time, learning after every call, `learning.jsonl`, corrector state per state); the sequential driver; the analysis (learning curves paired with floor and ceiling, k trajectories, residuals, verdicts); pre-declaration and results documents.

Out: cross-object validation (sub-project B), the top-face zero-cost rule as a condition (it would short-circuit learning for cans, whose top is visible; noted as a follow-up), identity errors (deferred by the user), closed-loop final approach, GraspNet.

## 3. Package additions

```
pilot/cap_pilot/amodal.py            # ShapeFeatures, shape_features, ContactObservation, observation_from_contact, AmodalCorrector, truth guard
pilot/cap_pilot/amodal_stats.py      # pure analysis: paired learning curves, truth k, k trajectories, residual metrics, verdicts, markdown
pilot/cap_pilot/primitive.py         # PrimitiveParams.contact_close_steps; Primitive._close_with_contacts; CallRecord.contact
pilot/cap_pilot/perception.py        # OBB.points, ObjectEstimate.points / cam_xyz; PoseEstimator records camera positions
pilot/cap_pilot/harness.py           # corrector injection; correction + shape features in perception.jsonl; learning.jsonl; corrector_state.json
pilot/scripts/run_online.py          # one sequential run: --condition, --order-seed, --limit
pilot/scripts/analyze_online.py      # amodal_report.md/json over a set of runs
pilot/tests/test_amodal.py, test_amodal_stats.py, additions to test_primitive.py, test_harness.py, test_perception.py
docs/capability-amodal-predeclaration.md, docs/capability-amodal-results.md
```

## 4. Contact signal

Closing ramp: instead of the binary gripper command, the executor sets the robosuite gripper ramp state directly, `current_action = (a, -a)` with `a = 1 - 2 (t + 1) / N` at control step `t` of `N = contact_close_steps`, and steps with a zero gripper command (sign 0 leaves the ramp where it was set). With `N = 60` each finger's position target moves 1.33 mm per 20 Hz step. After the ramp the executor restores the normal close command so later motions keep the fingers closed. `contact_close_steps = 0` keeps the old 15-step binary close (the P runs' executor).

Per control step and per finger `i` (1: pad on the +u side, 2: on the -u side; `u` = unit horizontal vector from pad 2's centre to pad 1's centre): a finger is in contact when any MuJoCo contact pairs one of its geoms (`gripper0_finger{i}_collision`, `gripper0_finger{i}_pad_collision`) with a geom whose body is not the robot's (`robot0*`, `gripper0*`). At the first such step the executor records the step index and the pad's inner-face xy `pad_centre_xy -/+ 0.004 u`. Also recorded: whether the finger was in contact before the ramp started (a finger landed on the object during the descent), the final gap `(pad1 - pad2) . u - 0.008`, and, after the lift, whether `finger_opening()` still exceeds 4 mm (`held_after_lift`). Diagnostic, truth-labelled, never read by the learner: the body name each finger first touched.

Derivation of the centre: let the object's true centre along `u` be `c` and its half-width `r`. If the first finger touches at face position `f_1 = c + s r` (`s` its side), the object's face is there at that moment whatever happens next. When both fingers are in contact and the closing stalls, the gap is `2r`. Hence `c = f_1 - s * gap / 2`. No assumption about pushing.

Executor changes are limited to the `grasp_exec` stage (the ramp) and one flag after `lift`; every outcome check stays as in M-v2. `executor.json` records `contact_close_steps`.

## 5. Corrector

```python
@dataclass
class ShapeFeatures:      # agent-visible, from the cleaned cloud and the camera
    H: float              # z_max(points) - table_top
    D: float              # extent of the points along d
    hd: float
    elev_deg: float       # elevation of the camera above the estimated centre
    d_xy: tuple           # unit vector centre -> camera, horizontal
    cam: str              # camera that produced the cloud: agentview for agent/union merges, robot0_eye_in_hand for wrist
    top_visible: bool     # the top slab (z > z_max - 6 mm) spans >= 70% of D (reported only)

def shape_features(points, center_xyz, cam_xyz, cam_name, table_top) -> ShapeFeatures

@dataclass
class ContactObservation:  # agent-visible
    residual_u: float      # (c_contact - c_raw) . u
    du: float              # d . u
    D: float
    gap_final: float
    w_est_u: float         # extent of the estimate's points along u
    contact_at_start: bool

def observation_from_contact(contact: dict, c_raw_xy, points, d_xy) -> ContactObservation | None   # None when no finger touched

class AmodalCorrector:
    def __init__(self, structure="binned", signal="contact", hd_edges=(0.6, 2.0), elev_edges=(50.0, 70.0),
                 arms=(0.0, 0.1, 0.2, 0.3, 0.4), clip=(-0.5, 1.0), min_du=0.5, min_gap=0.004, width_tol=0.02, seed=0)
    def key(self, f: ShapeFeatures) -> tuple            # ("flat"|"medium"|"tall", "low"|"mid"|"high"); global: ("all",)
    def coefficient(self, f) -> tuple[float, int]        # (k, n_observations) for the structure; bandit: arm with highest posterior mean
    def correct(self, center_xy, f) -> tuple[np.ndarray, dict]   # corrected xy and {"k", "n", "key", "arm"}; bandit samples the arm here
    def observe(self, f, obs: ContactObservation) -> dict        # contact signal; returns {"used": bool, "reason", "k_obs", "k_after", "n"}
    def reward(self, f, arm_info: dict, success: bool) -> dict   # binary signal (bandit only)
    def state(self) -> dict; @classmethod load(cls, d)
```

Truth guard: `observe` and `reward` raise `ValueError` when the observation's field names or the `arm_info` keys contain `true`, `truth` or `err`; a test passes a subclass with such a field and expects the error. `amodal.py` imports nothing from `scene`, `harness` or `primitive`.

`param` structure: `k(hd) = clip(a + b hd, 0, 1)`, `(a, b) = argmin sum (k_obs_i - a - b hd_i)^2 + (a^2 + b^2)`, solved in closed form on every observation; the elevation bin is ignored (one line per run). Bandit per key: `alpha[arm], beta[arm]`; `correct` draws `theta ~ Beta` per arm and uses `argmax`, returning the arm index in `arm_info`; `reward` increments `alpha` or `beta` of that arm.

## 6. Harness integration

`Harness(..., corrector=None, contact_close_steps=0)`. In `estimate()`, for every non-failed estimate with points: `f = shape_features(...)`; `center_raw = center.copy()`; `center, info = corrector.correct(center[:2], f)` (z untouched); the estimate keeps `f` and `info` for the call that plans on it. `bias_xy` and a corrector are mutually exclusive (assertion). The `perception.jsonl` row gains `shape` (the features), `k_used`, `n_key`, `key`, `arm`, `center_raw`, and the truth diagnostics `err_raw_xy` (raw minus truth) next to the existing `err_xy` (corrected minus truth), plus `k_true` = `(c_raw - c_true) . d / D`.

After each executed call in `run_layout`: if the corrector is set and `rec.contact` is not None, build the observation from the raw estimate the call planned on (the object's estimate at `est0` for `call_index 0`, the fresh one otherwise) and call `observe` (contact signal) or `reward` (binary signal, `success = rec.contact["held_after_lift"]`). Write a `learning.jsonl` row: `call_id, obj, plan, call_index, state_index, key, k_before, k_after, n, used, reason, k_obs, residual_u, du, gap_final, w_est_u, contact_at_start, held_after_lift`, and truth diagnostics `true_residual_u` (true centre before the call minus raw estimate, along `u`), `intended_object` (both first-contact bodies are the target's), `k_true`. After every state, `corrector_state.json` is rewritten and `state_index` is appended to the plan rows.

`executor.json` gains `"corrector": {structure, signal, hd_edges, elev_edges, arms, order_seed}` and `params.contact_close_steps`.

## 7. Runs

`run_online.py --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/o_<cond>_s<seed> --condition <cond> --order-seed <seed> [--limit N]`, conditions: `none`, `priv` (uses `perception_a/bias.json`), `binned`, `global`, `param`, `bandit`. All with `--perception sam3 --contact-close 60`. Order: the 336 `(layout, k)` pairs shuffled with `default_rng(order_seed)`. Three processes at a time (GPU 1 memory with the SAM3 server). Expected 60-90 minutes per run.

| run | structure | signal | k source |
| --- | --- | --- | --- |
| o_none_s0 | - | - | 0 (floor) |
| o_priv_s0 | - | - | Stage A bias per object (ceiling) |
| o_binned_s0, s1, s2 | binned | contact | learned |
| o_global_s0 | global | contact | learned |
| o_param_s0 | param | contact | learned |
| o_bandit_s0 | binned | binary | learned |

## 8. Analysis and pre-declared criteria

All success comparisons are paired on `(layout_id, k, plan)` with a parent-level bootstrap (`paired_run_diff`). Windows: the state order split into 6 windows of 56 states; "final third" = the last 112 states of the order. Gain fraction of a run in a window: `(success_run - success_none) / (success_priv - success_none)` on that window's states.

- **A-1 (learns)**: `binned`, each ordering: final-third gain fraction >= 0.8; and the paired difference `binned - none` on the final third has a CI excluding 0.
- **A-2 (fast)**: in the cans' key (`medium`, `low`), `|k - k_true| <= 0.05` from the 20th contact observation of that key onward, where `k_true` is the median truth k of that key in `o_none` (expected about 0.19).
- **A-3 (structure)**: `binned - global` paired over all plans > 0 with CI excluding 0, and for at least one object the per-object grasp success (calls on that object, by intended target) under `global` is below `binned` with CI excluding 0.
- **A-4 (good enough, not zero)**: on estimates of the cans whose grasp closed on the intended object, in the final third: median `|err_xy|` after correction <= 5 mm (raw 13 mm), and the fraction within half the slack (4.25 mm) >= 0.9 times the same fraction in `o_priv`. The residual distribution is reported (expected median 2-3 mm).
- **A-5 (signal value)**: contact observations needed for A-2 vs the number of rewarded pulls until the bandit's best arm is 0.2 and stays; final-third success of `bandit` vs `binned` (paired).
- **A-6 (signal accuracy)**: over `o_none`'s learning rows with a contact, `residual_u - true_residual_u`: median absolute error <= 2 mm, and <= 1 mm when `contact_at_start` is false.
- **A-7 (slowed closing is neutral)**: `o_none` vs `p_raw` and `o_priv` vs `p_corr` paired success differences within +-0.03 or CI including 0.
- `param`: reported (final-third gain fraction, fitted `(a, b)`, predicted k at hd 0.3 and 1.2 against the truth k); no verdict, it is sub-project B's hypothesis.

Report: `amodal_report.md/json` with the learning curves (success per window per run with `none` and `priv` on the same windows), k trajectories per key, truth k per key, residual tables, the verdicts above, and the identity-error rate per run (fraction of executed grasps whose first contact was not the intended object).

## 9. Testing

Pure (default suite): `shape_features` on a synthetic upright box cloud (H, D, hd, elevation, d direction, top_visible) and a flat one; `observation_from_contact` on synthetic logs (both fingers, one finger, none -> None; sign convention: an object offset by +5 mm along u gives residual +5 mm); corrector: key bins at the edges, `correct` subtracts `k D d`, `observe` gating reasons, median update, clip, `global` shares one key, `param` fits a line through two clusters and clips, bandit posterior updates and reporting, truth guard raises, `state`/`load` round trip; stats: paired windows, gain fraction, k trajectory and the A-2 test on synthetic rows, truth k, residual metrics, verdict rules on synthetic runs.

Slow (scene, no server): the probe as a test: a can grasp planned on a state shifted by -8 mm along the closing axis, closed with `contact_close_steps = 60`, recovers the shift within 1.5 mm from `rec.contact` through `observation_from_contact`; `held_after_lift` true after a successful lift; a harness run with a fake estimator (constant +12 mm offset, synthetic cloud) and `binned` corrector writes `learning.jsonl` rows with `used = true` and drives `k` toward the offset over a few calls.

Server-dependent: `run_online.py --limit 2` produces plans, perception rows with `shape`, and learning rows.

## 10. Documents

`docs/capability-amodal-predeclaration.md` (Sections 7-8 frozen before the runs), `docs/capability-amodal-results.md`, ledger under `.superpowers/sdd/2026-09-27-amodal-corrector/`.
