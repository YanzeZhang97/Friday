# Interface reference: the `cap_pilot` modules agent v1 builds on

Read-only survey of `Friday/pilot` (package `cap_pilot`, `scripts/`, `tests/`) on 2026-10-03. `def` lines in code blocks are copied verbatim from the source (inline comments sometimes trimmed); dataclass fields keep their exact `name: type = default` text, several per line where marked `# fields:`. All modules use `from __future__ import annotations`. Conventions: quaternions wxyz; world frame, metres; images (H, W, 3) uint8, top row first; cameras `"agentview"`, `"robot0_eye_in_hand"` (wrist), `"sideview"` (spare, world-attached). **(truth)** = depends on the simulator's true state (evaluation only, never agent-visible). Paths are relative to `Friday/pilot`.

**Read first: gaps between the code and what a plan might assume**
1. `PredicateEvaluator` has no placed / in-basket predicate (Section 7). "In basket" exists only as `Primitive.dest_check(obj, dest, pos)` and `Scene.native_success()` (truth). `PredicateEvaluator` iterates the scene-1 `scene.MOVABLE` list, so passing it a scene-2 `WorldState` raises `KeyError` in `_pose_objects`. I found this by reading the code; it was not run.
2. `CallRecord` has no top-level field for gripper width, lifted or held. Use `contact["gap_final"]` or `contact["held_after_lift"]` (both only when `contact_close_steps > 0`), the `opening=` text in the `grasp_exec` detail, or `Scene.finger_opening()`.
3. These names do not exist: `AmodalCorrector.update/to_dict/from_dict` (use `observe`, `reward`, `state()`, `load()`), `Kin.fk` (use `fk_hand`, `fk_tcp`), and a SceneConfig basket field. The basket is `fixtures == ("basket_1",)`, and the name `"basket_1"` is hard-coded in `layouts.full_poses`, `Primitive.nominal_state`, `Scene` (site `basket_1_contain_region`) and `predicates`.
4. The record builders in `observe_measure` and `grounding_measure` need `truth_xy`. They write truth fields (`landing`, `err_norm`, `err_xy`, `bias_d`, `k_true`) into the same dicts as the agent-visible fields. `candidates()` copies the truth `landing` into every candidate. `landing()` raises `ValueError` on an empty truth dict.
5. `estimate_to_state` takes z, tilt and can yaw from the true state. It does the same for every object it is not given (fixtures, parked objects). So a "placed" test run on such a state uses the true z.
6. `stable_seed` lives in `primitive.py`. Importing it also imports `scene` (LIBERO and mujoco; module-level `bootstrap.setup` sets `CUDA_VISIBLE_DEVICES`) and `kinematics` (jax and pyroki). The same applies to `observe_measure`, `grounding_measure`, `collision`, `planner`, `predicates` and `harness`. These modules are import-light: `perception`, `grounding`, `observe`, `amodal`, `calibration`, `scenecfg`, `layouts`.
7. `layouts.load_specs(config)` is process-global (`_LOADED`). `Harness` calls it; `Scene` does not. `perception.max_footprint` reads the active specs, and the tests reset them in an autouse fixture.
8. `Memo` caches by `id(rgb)`, so keep the frames alive and call `clear()` once per state. The scripts call `bootstrap.setup(...)` at module level; tests run them through `runpy.run_path`.

## 1. `cap_pilot/perception.py`

```python
PROMPTS = {"cream_cheese_1": "cream cheese box", "alphabet_soup_1": "alphabet soup", "tomato_sauce_1": "tomato sauce"}
WORKING = ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1");  BOX_OBJECTS = ("cream_cheese_1",)
CAMS = ("agentview", "robot0_eye_in_hand");  VIEWS = ("multiview", "agentview", "wrist")
GROSS_ERR_M = 0.03;  MERGE_THRESH_M = 0.01;  MIN_POINTS = 10;  MJOBJ_GEOM = 5
OPENCV_FROM_MUJOCO = np.diag([1.0, -1.0, -1.0])     # MuJoCo camera (looks along -z, y up) -> OpenCV (z forward, y down)
class PerceptionUnavailable(RuntimeError):            # server unreachable (connection error); a non-200 reply does NOT raise
@dataclass
class CameraFrame:   # fields: name: str; rgb: np.ndarray; depth: np.ndarray; seg: np.ndarray | None; K: np.ndarray; R_cv: np.ndarray; t: np.ndarray;
                     #         _pts: np.ndarray | None = None
    def points_world(self) -> np.ndarray:
def capture(scene, cam: str, W: int = 800, H: int = 512, seg: bool = True) -> CameraFrame:
def intrinsics(fovy_deg: float, W: int, H: int) -> np.ndarray:
def project(pts_cam: np.ndarray, K: np.ndarray) -> np.ndarray:
def deproject(depth: np.ndarray, K: np.ndarray) -> np.ndarray:
def to_world(pts_cam: np.ndarray, R_cv: np.ndarray, t: np.ndarray) -> np.ndarray:
```
- `capture` renders RGB and real depth (`get_real_depth_map`), both flipped to top-row-first. It renders segmentation only when `seg=True`; `PoseEstimator` passes `seg=False`. `rgb` is (H, W, 3) uint8, `depth` (H, W) float32 in metres, `seg` (H, W, 2) = (objtype, id) **(truth)** or None. `K = intrinsics(cam_fovy, W, H)`, `R_cv = cam_xmat @ OPENCV_FROM_MUJOCO`, and `t = cam_xpos` (3,).
- `points_world()` returns (H*W, 3) world points in row-major order, cached; index it with `mask.ravel()`. `intrinsics`: f = 0.5*H/tan(fovy/2), principal point (W/2, H/2). `deproject` returns (H*W, 3) camera-frame points in OpenCV axes (x right, y down, z forward). `project` returns (N, 2) float pixels (u, v). `to_world` is `pts @ R_cv.T + t`.

```python
@dataclass
class ObjectEstimate:   # fields, in order (exact text):
    # name: str; view: str; center: np.ndarray | None = None; yaw: float | None = None; R: np.ndarray | None = None; extent: np.ndarray | None = None
    # n_points: int = 0; scores: dict = field(default_factory=dict); score_gap: dict = field(default_factory=dict); mask_px: dict = field(default_factory=dict)
    # merge_mode: str = "none"; failed: bool = True; reason: str = ""; time_s: float = 0.0; points: np.ndarray | None = None  (cleaned cloud, not serialised)
    # cam_xyz: dict = field(default_factory=dict) (camera positions of the frames); center_raw: np.ndarray | None = None (centre before correction);
    # shape: object = None (amodal.ShapeFeatures); corr_info: dict | None = None (corrector output)  -- these three set by the harness
    # grounding: dict = field(default_factory=dict)   (per camera: CamGrounding.to_dict())
    def to_dict(self) -> dict:
```
`center` is the (3,) world OBB centre, `R` the (3, 3) box axes, `extent` the (3,) side lengths, `yaw` the angle in [0, pi) of the longest horizontal axis. `scores`, `score_gap` and `mask_px` are keyed by camera. `merge_mode` is `"agent" | "wrist" | "union" | "none"`. On failure `failed=True` with `reason` `"no_mask"` (empty cloud) or `"too_few_points"`. `view` is the view asked for. `cam_xyz` is `{cam: [x, y, z]}`. `to_dict()` is JSON-safe and omits `points`.

```python
@dataclass
class CamGrounding:   # fields: used: str; point: tuple | None = None; point_hi: tuple | None = None; raw: str = ""; latency_s: float = 0.0;
                      # rule: str | None = None; n_masks: int = 0; mask_scores: list = field(default_factory=list); mask_px: list = field(default_factory=list);
                      # n_instances: int = 0; instance_index: int | None = None; flag: str | None = None
    def to_dict(self) -> dict:
class GroundedMasks(dict):
    def __init__(self, masks: dict, grounding: dict):
class TextGrounder:
    name, scale = "text", 1
    def __init__(self, sam3):
    def masks(self, frames: dict, prompt: str, frames_hi: dict | None = None) -> dict:
```
`CamGrounding.used` is one of `text | point | text_fallback | none | point_instance`. `point` is the pixel in the 1x frame handed to SAM3, `point_hi` the pixel in Molmo's larger frame, and `flag` (hybrid only) is `None | "point_outside_text" | "no_point"`. `GroundedMasks` is `{cam: (mask | None, score, gap, dt)}` plus `.grounding = {cam: CamGrounding.to_dict()}`. `TextGrounder.masks` returns a `GroundedMasks` holding `best_result(sam3.segment(fr.rgb, prompt, cam=cam))` per camera. `.sam3` is the client and `.last = {cam: CamGrounding}`.

```python
class Sam3Client:
    def __init__(self, url: str = "http://127.0.0.1:8114", timeout=(5.0, 120.0)):
    def alive(self) -> bool:
    def segment(self, rgb: np.ndarray, prompt: str, cam: str | None = None) -> list:
    def segment_point(self, rgb: np.ndarray, xy) -> list:
```
- `.url` (trailing `/` stripped) and `.timeout`. `alive()` sends GET `/health` with a 3 s timeout: any HTTP answer, 404 included, counts as True; a connection error is False.
- `segment` POSTs `{"image_base64": PNG, "text_prompt": prompt}` to `/segment`. It returns `[{"mask": bool (H, W), "box": list, "score": float, "label": str}, ...]` in server order (unsorted), `[]` on a non-200 reply, and raises `PerceptionUnavailable` on a connection error. `cam` is ignored by the client; fakes record it.
- `segment_point` POSTs `{"image_base64", "point_coords": [x, y]}` to `/segment_point`. It returns the three multimask outputs `[{"mask": bool (H, W), "score": float}, ...]` in server order (the docstring says best score first), or `[]` on a non-200 or empty reply.

```python
class PoseEstimator:
    mode = "sam3_obb"
    def __init__(self, scene, client, prompts: dict | None = None, W: int = 800, H: int = 512, seed: int = 0, grounder=None):
    def capture_views(self, cams=CAMS, seg: bool = False, scale: int = 1) -> dict:
    def masks(self, frames: dict, name: str, frames_hi: dict | None = None) -> dict:
    def estimate_from_masks(self, frames: dict, name: str, masks: dict, view: str) -> ObjectEstimate:
    def estimate(self, names, view: str = "multiview", frames: dict | None = None, frames_hi: dict | None = None) -> dict:
    def estimate_with_fallback(self, names, view: str = "multiview", frames: dict | None = None, frames_hi: dict | None = None) -> dict:
```
- Attributes: `.scene` (may be None for offline use), `.client` (a `Sam3Client` or a `Memo`) and `.prompts` (default `scene.config.prompts`, else `PROMPTS`). `.W = 800` and `.H = 512`. `.rng = np.random.default_rng(seed)` drives the 0.1 mm jitter in `fit_obb`; the measurement code reseeds `est.rng` before every fit. `.grounder` defaults to `TextGrounder(client)`.
- `capture_views` returns `{cam: CameraFrame}` rendered at (W*scale, H*scale). `masks(frames, name, frames_hi)` is `grounder.masks(frames, prompts[name], frames_hi)`.
- `estimate_from_masks` takes `masks` as `{cam: (mask | None, score, gap, dt)}`. With `view="multiview"` it merges the agentview and wrist clouds via `merge_views`; `"agentview"` or `"wrist"` uses that camera's cloud only, so a one-camera `frames` dict works. Then `fit_obb`. `time_s` is the fit time plus the sum of the `dt`s.
- `estimate` returns `{name: ObjectEstimate}`. `estimate_with_fallback` tries `[view] + the other VIEWS` per object and keeps the first success, or the last failed estimate. A grounder with `scale > 1` needs `frames_hi`: it raises `ValueError` if the caller passed `frames` without them, and renders them itself if the caller passed neither.

```python
def best_result(results: list) -> tuple:
def merge_views(pts_agent, pts_wrist, score_agent: float, score_wrist: float, thresh: float = MERGE_THRESH_M):
def estimate_to_state(true_state, estimates: dict, canonical: dict, fallback: dict | None = None, box_like=BOX_OBJECTS):
def fit_obb(pts, rng) -> OBB | None:          # DBSCAN(eps=0.005, min_samples=10), jitter, outlier removal (20, 2.0), open3d OBB
def yaw_from_obb(obb: OBB) -> float:
def principal_camera(est: "ObjectEstimate") -> str:      # "robot0_eye_in_hand" if merge_mode == "wrist" else "agentview"
def self_signals(est: ObjectEstimate, max_footprint_m: float) -> dict:
def max_footprint(name: str) -> float:        # 2 * max(layouts.spec(name).half_xy)
def truth_mask(seg: np.ndarray, geom_ids) -> np.ndarray:   # (truth)
def mask_iou(a: np.ndarray, b: np.ndarray) -> float:
def body_geoms(scene, name: str) -> list:
```
- `best_result` returns `(mask bool | None, score, gap)`: the highest-scored result, with gap = best minus second-best score; `[]` gives `(None, 0.0, 0.0)`.
- `merge_views` returns `(points (N, 3), mode)`. It takes the union when the nearest agent-to-wrist point distance is below `MERGE_THRESH_M = 0.01`. Otherwise it returns `"wrist"` if `score_wrist > score_agent`, else `"agent"`. If only one cloud is non-empty, that cloud is returned.
- `estimate_to_state` returns `(WorldState, info)` with `info = {"source": {name: est.view | "fallback" | "none"}, "failed": [names]}`. A usable estimate sets the position to `(center x, center y, TRUE z)`. The orientation becomes `Rz(est.yaw) * canonical[name]` for names in `box_like` (when yaw is not None) and stays the TRUE quaternion otherwise. A failed estimate takes `fallback[name]` (a previous `(pos, quat)`) if available. Otherwise the object goes into `info["failed"]` and keeps its TRUE pose as a placeholder, which must not be planned on. Objects not in `estimates` keep their true poses, and `robot_q` is copied.
- `self_signals` returns agent-visible features: `p_score_agent`, `p_score_wrist`, `p_score_gap`, `p_n_points`, `p_extent_ratio`, `p_merge_mode` (agent 0, wrist 1, union 2) and `p_failed`. `OBB` fields: `center: np.ndarray; R: np.ndarray; extent: np.ndarray; n_points: int; points: np.ndarray | None = None`.

## 2. `cap_pilot/grounding.py`

```python
MOLMO_URL = "http://127.0.0.1:8122/v1"
MOLMO_MODEL = "allenai/Molmo2-8B"
RULES = ("max_score", "largest");  FALLBACKS = ("text", "none")
GROUNDINGS = ("text", "point", "point_whole", "point2x", "point2x_whole", "point_whole_strict", "point2x_whole_strict", "hybrid2x")
_POINT_SPECS = {"point": ("max_score", "text", 1), "point_whole": ("largest", "text", 1), "point2x": ("max_score", "text", 2),
                "point2x_whole": ("largest", "text", 2), "point_whole_strict": ("largest", "none", 1), "point2x_whole_strict": ("largest", "none", 2)}
@dataclass
class PointAnswer:   # fields: xy: tuple | None; raw: str; latency_s: float
class MolmoClient:
    def __init__(self, url: str = MOLMO_URL, model: str = MOLMO_MODEL, timeout=(5.0, 120.0)):
    def alive(self) -> bool:
    def point(self, rgb, prompt: str) -> PointAnswer:
def parse_point(text: str, W: int, H: int):
def scale_point(xy, factor: float):
def choose_mask(results: list, rule: str) -> tuple:
def point_in_mask(mask, xy):
def pixel_world(frame, xy) -> np.ndarray:
def landing(xy, truth_xy: dict, own: str, tol: float = 0.03) -> str:
def instance_containing(results: list, xy):
def build_grounder(name: str, sam3, molmo=None):
```
- `MolmoClient` exposes `.url` (trailing `/` stripped), `.model` and `.timeout`. `alive()` is GET `{url}/models` returning status 200. `point` POSTs `{url}/chat/completions` with content `[{"type": "text", "text": f"Point at {prompt}"}, {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}}]`, `max_tokens` 1024, `temperature` 0.0 and `stop` `["<|endoftext|>"]`. It returns `PointAnswer(parse_point(text, W, H), text, dt)`, where W and H are the sent image's size and `raw` is `""` on a non-200 reply. A connection error raises `PerceptionUnavailable`.
- `parse_point` uses ASPIRE's `_parse_points` (Molmo2 `<points coords>`, Molmo1 `<point x y>`, legacy formats, plain pairs). It returns the first point as an integer pixel clipped to the frame, or None for no point ("There are none.") or malformed coordinates. `scale_point` maps a pixel of an image `factor` times larger back to the base frame (rounded); None stays None.
- `choose_mask` returns `(mask, score, gap)` from the point-prompt outputs: `"max_score"` (ASPIRE's choice) or `"largest"` (most pixels). Any other rule raises `ValueError`; `[]` gives `(None, 0.0, 0.0)`. `point_in_mask` returns a bool (False outside the frame), or None if the mask or xy is None. `pixel_world` returns the (3,) world point under a pixel, clipped to the frame, via `points_world()`.
- **(truth)** `landing(xy, truth_xy, own, tol)` checks the planar distance: it returns `own` when within `tol` of it, else the nearest other body within `tol`, else `"<nowhere>"`. An xy of None gives `"<none>"`. `truth_xy` is `{name: (x, y[, z])}`.
- `instance_containing` returns `(rank, result)` for the highest-scored text instance whose mask holds the pixel, with the rank counted in score-descending order. It returns `(None, None)` when there is no point, no instances, or no hit.
- `build_grounder` maps `"text"` to `TextGrounder(sam3)` and `"hybrid2x"` to `HybridGrounder(molmo, sam3, scale=2)`; any other `_POINT_SPECS` name gives `PointGrounder(molmo, sam3, rule, fallback, scale)`. An unknown name, or a missing `molmo` for a non-text name, raises `ValueError`.

```python
@dataclass
class CamChoice:   # fields: mask: np.ndarray | None; score: float; gap: float; info: CamGrounding;
                   #         text: list (text instances, score-descending); point_results: list | None (point-prompt masks when asked, else None)
class HybridGrounder:
    def __init__(self, molmo, sam3, scale: int = 2):
    @property
    def name(self) -> str:           # "hybrid" + ("" if scale == 1 else f"{scale}x")
    def ground_camera(self, fr, src, prompt: str, cam: str) -> CamChoice:
    def masks(self, frames: dict, prompt: str, frames_hi: dict | None = None) -> GroundedMasks:
class PointGrounder:
    def __init__(self, molmo, sam3, rule: str = "largest", fallback: str = "text", scale: int = 1):
    @property
    def name(self) -> str:           # "point" + ("" | "2x") + ("_whole" if largest) + ("_strict" if fallback none)
    def masks(self, frames: dict, prompt: str, frames_hi: dict | None = None) -> dict:
```
- `HybridGrounder` exposes `.molmo`, `.sam3`, `.scale` (an int below 1 raises `ValueError`) and `.last = {cam: CamGrounding}`.
- `ground_camera(fr, src, prompt, cam)`: `fr` is the 1x frame used for SAM3 and depth; `src` is what Molmo sees (`fr` itself at scale 1). Calls run in order: `sam3.segment(fr.rgb, prompt, cam=cam)` (sorted into `CamChoice.text`), then `molmo.point(src.rgb, prompt)`. The point is scaled back and clipped to the 1x frame.
- If an instance holds the point, the highest-scored one is used (`used="point_instance"`, `instance_index` = its rank; gap = the text top gap). If none does, `segment_point` runs (`flag="point_outside_text"`, `used="point"`, `point_results` set, mask chosen by `max_score`). If SAM3 returns no point mask, the top text instance is used (`used="text_fallback"`). With no point at all, the top text instance is used (`flag="no_point"`, `instance_index` 0, or None when there are no instances).
- `masks()` calls `ground_camera` per camera and raises `ValueError` unless `frames_hi[cam]` is exactly `scale`x the frame.
- `PointGrounder`: Molmo point, then `segment_point`, then `choose_mask(rule)`. With no point or no point mask, `fallback="text"` uses that camera's text mask (`used="text_fallback"`) and `"none"` contributes no cloud (`used="none"`).

## 3. `cap_pilot/grounding_measure.py`

```python
CONDITIONS = {"T": ("text",), "P": ("max_score", "text", 1), "P_whole": ("largest", "text", 1), "P2x": ("max_score", "text", 2),
              "P2x_whole": ("largest", "text", 2), "P_strict": ("largest", "none", 1), "P2x_strict": ("largest", "none", 2)}
class Memo:
    def __init__(self, sam3, molmo):
    def clear(self):
    def segment(self, rgb, prompt, cam=None):
    def point(self, rgb, prompt):
    def segment_point(self, rgb, xy):
def grounders_for(memo: Memo, with_2x: bool = True) -> dict:
def mask_landing(frame, mask, truth_xy: dict, own: str) -> str:
def condition_summary(e, obj: str, truth_xy: dict, table_top: float) -> dict:
def _answer_kind(ans) -> str:
def measure_state(est, grounders: dict, frames: dict, frames_hi: dict | None, working, prompts: dict, truth_xy: dict, table_top: float, meta: dict) -> list:
```
- `Memo` stands in for both clients: it has `segment` and `segment_point` (SAM3) and `point` (Molmo), but no `alive`, `url` or `model`. One `Memo` can therefore be `PoseEstimator(scene, memo)`'s client and both arguments of `HybridGrounder(memo, memo, scale=2)`. `.sam3` and `.molmo` are the wrapped clients.
- Cache keys: `segment` uses `(id(rgb), prompt)`, and `cam` is not part of the key. `point` uses `(id(rgb), prompt)`. `segment_point` uses `(id(rgb), int(xy[0]), int(xy[1]))`. A hit returns the very same list or `PointAnswer` object, so do not mutate it.
- `n_calls = {"segment": int, "point": int, "segment_point": int}` counts real server calls (cache misses). `clear()` empties the three caches (`_seg`, `_pt`, `_segp`) and zeroes `n_calls`; call it per state, because a freed array's `id` can be reused.
- **(truth)** `mask_landing` applies `landing()` to the median world xy of the mask's pixels, or returns `"<none>"` for an empty mask. `condition_summary` returns `{"failed", "reason", "center", "extent", "n_points", "merge_mode", "scores", "mask_px", "grounding", "err_xy", "err_norm", "landing", "bias_d", "k_true", "shape"}`. Of these, `err_xy`, `err_norm`, `landing`, `bias_d` (error · d) and `k_true` (bias_d / D) are truth; `shape` is the `ShapeFeatures.to_dict()` of the principal camera's cloud.
- `_answer_kind(ans)` returns `"point"` if `ans.xy` is not None, `"error"` if `ans.raw == ""` (non-200), `"none"` if `"none"` appears in `raw.lower()`, and `"garbled"` otherwise. `grounders_for` returns `{"T": TextGrounder(memo), ...: PointGrounder(memo, memo, rule, fallback, scale)}` and leaves out the 2x conditions when `with_2x=False`.

## 4. `cap_pilot/observe.py`

```python
WRIST_CAM = "robot0_eye_in_hand";  WRIST_FOVY = 75.0
WRIST_MOUNT = (np.array([0.05, 0.0, 0.0]), np.array([0.0, 0.7071067811865476, 0.7071067811865476, 0.0]))   # camera in the hand frame (pos, quat wxyz), read from the model
AGREE_M = 0.03               # two planar centres within this are "the same body" (dedup, cross-view agreement, adoption)
ROLLS_DEG = (0.0, 45.0, -45.0, 90.0, -90.0, 180.0)
IK_POS_TOL, IK_ANG_TOL_DEG = 0.006, 4.0            # the planner's Cartesian-path acceptance
UP = np.array([0.0, 0.0, 1.0])
@dataclass(frozen=True)
class ViewSpec:   # fields: name: str; tier: str ("S": 0.35 m, above every object; "C": 0.22 m, among the objects); azimuth_deg: float | None (relative
                  #   to the agentview's horizontal direction u: 0 agentview side, 180 robot side; None top-down); elevation_deg: float; distance: float
FAMILY = (ViewSpec("S180", "S", 180.0, 55.0, 0.35), ViewSpec("S90", "S", 90.0, 55.0, 0.35), ViewSpec("S-90", "S", -90.0, 55.0, 0.35),
          ViewSpec("S0", "S", 0.0, 55.0, 0.35), ViewSpec("C180", "C", 180.0, 60.0, 0.22), ViewSpec("C0", "C", 0.0, 60.0, 0.22),
          ViewSpec("Ctop", "C", None, 90.0, 0.22))
A_SPECS = (ViewSpec("A-S", "S", None, 55.0, 0.35), ViewSpec("A-C", "C", None, 60.0, 0.22))
A_NAMES = ("A-S", "A-S2", "A-C", "A-C2")      # candidate-aware views: robot's side, then the mirrored side, S tier then C tier
ORDER = A_NAMES + tuple(v.name for v in FAMILY)   # 11: A-S A-S2 A-C A-C2 S180 S90 S-90 S0 C180 C0 Ctop
TIER = {**{n: ("S" if n.startswith("A-S") else "C") for n in A_NAMES}, **{v.name: v.tier for v in FAMILY}}
def camera_pose(c, u, spec: ViewSpec) -> tuple:
def candidate_views(cands: list, u) -> list:
def horizontal_dir(cam_pos, c) -> np.ndarray:
def look_at(cam_pos, target, up) -> np.ndarray:
def hand_pose_from_camera(cam_pos, cam_quat, roll_deg: float = 0.0) -> tuple:
def camera_from_hand(hand_pos, hand_quat) -> tuple:
def reachability(kin, world, cam_pos, cam_quat, ctx_est, ctx_true, rolls=ROLLS_DEG) -> dict:
def rot_to_quat(R) -> np.ndarray:            # 3x3 -> wxyz
def quat_to_rot(q) -> np.ndarray:            # wxyz -> 3x3
```
- `camera_pose(c, u, spec)` returns `(pos, quat wxyz)` of a family view of centre `c` (3,), where `u` is the agentview's horizontal viewing direction. The horizontal viewing direction (toward `c`) is `R(azimuth) u`, so the camera sits at `c - distance*cos(elev)*R(az)u + distance*sin(elev)*z` and looks at `c`: azimuth 0 puts it on the agentview's side, 180 on the robot's. With `azimuth None` it is straight above `c`, with the image's up along `u`.
- `horizontal_dir(cam_pos, c)` returns the unit (3,) horizontal vector from the camera to `c`, raising `ValueError` when the camera is above `c`. `look_at` returns MuJoCo camera axes (columns x, y, z; the camera looks along -z) and raises `ValueError` when `up` is parallel to the viewing direction.
- `candidate_views(cands, u)` takes `cands = [{"center": [x, y(, z)], ...}]` and returns `[]` or four dicts `{"name", "cam_pos", "cam_quat", "c1", "c2", "same_as"}` named `A-S, A-S2, A-C, A-C2`. With two or more distinct candidates, it looks at the midpoint of the two farthest apart, perpendicular to their line. It views first from the robot's side (direction · u < 0), then from the mirrored side (`...2`), with `same_as` None. With one candidate it uses the S180 / S0 / C180 / C0 family poses, and `same_as` names them. The target z is the mean candidate z if given, else 0.47.
- `hand_pose_from_camera` returns `(hand_pos, hand_quat)` that puts the wrist camera at the pose after rolling about the viewing axis; `camera_from_hand` is the forward map.
- `reachability` loops over rolls, then over IK starts `[None] + kin.SEEDS` via `kin.ik_hand(hp, hq, init=init)`. A solution is accepted when `pos_err < 0.006`, `ang_err_deg < 4.0` and `within_limits`. It then calls `world.check(q, ctx_est)`; if that is free, it also calls `world.check(q, ctx_true)` **(truth)** and returns.
- Return keys (always all present): `ik_ok`, `available`, `roll_deg`, `q` (7 floats or None), `pos_err`, `ang_err`, `free_est`, `pairs_est` (at most 5 entries of `[n1, n2, dist]`), `free_true`, `pairs_true`, `n_ik`. If solutions exist but none is free, the first solution is returned with `available False`, `free_true None` and `pairs_true []`. If there is no solution, `ik_ok` is False and the other values are None or `[]`.

```python
class PosedWristCapture:
    def __init__(self, scene):
    def __enter__(self):
    def capture(self, q, scale: int = 1, W: int = 800, H: int = 512):
    def __exit__(self, *exc):
class VirtualCamera:
    def __init__(self, scene, cam: str = "sideview", fovy: float = WRIST_FOVY):
    def __enter__(self):
    def capture(self, pos, quat, scale: int = 1, W: int = 800, H: int = 512):
    def __exit__(self, *exc):
```
- `PosedWristCapture.__enter__` saves `scene.snapshot()`. `capture(q, scale, W, H)` writes the 7 joint values plus open fingers `[0.04, -0.04]` into `qpos` and calls `mj_forward` without stepping physics. It returns `CameraFrame` `"robot0_eye_in_hand"` at (W*scale, H*scale) with `seg=None`. `__exit__` calls `scene.restore(snap)`, which is bit-exact.
- `VirtualCamera` requires a world-attached camera (otherwise `ValueError`). Inside the context, `capture(pos, quat, ...)` sets the camera's `cam_pos`, `cam_quat` and `cam_fovy` (75) and renders a frame named `cam` with no arm in view. `__exit__` restores the three model fields.

## 5. `cap_pilot/observe_measure.py`

```python
X_THRESHOLDS = (0.02, 0.03, 0.04);  HOME_CAMS = ("agentview", "robot0_eye_in_hand")
def single_view_estimate(est, frame, obj: str, mask, score: float, gap: float, seed: int):
def est_summary(e, obj: str, truth_xy: dict):
def cam_record(hybrid, est, frame, frame_hi, prompt: str, obj: str, truth_xy: dict, seed: int, hypothetical: bool = False) -> dict:
def candidates(home: dict) -> list:
def trigger_flags(home: dict, merged_xy: dict, obj: str, working) -> dict:
def adoption(cands: list, views: list, order=ORDER, tol: float = AGREE_M) -> dict:
def control_sampled(layout_id: str, k: int, obj: str, frac: float) -> bool:
def observe_object(hybrid, est, obj: str, prompt: str, truth_xy: dict, home: dict, c, u, h_ests: dict, observe_fn, seed_parts: tuple, keep: list) -> dict:
def measure_state_observe(est, memo, hybrid, grounders: dict, frames: dict, frames_hi: dict, working, prompts: dict, truth_xy: dict, table_top: float,
                          meta: dict, observe_fn, control_frac: float = 0.2) -> list:
```
- `single_view_estimate` sets `est.rng = default_rng(seed)` and fits one camera's mask through `estimate_from_masks({key: frame}, ...)`. The key is `"agentview"` for that frame and `"robot0_eye_in_hand"` for any other frame name; the view is `"agentview"` or `"wrist"` to match. It returns an `ObjectEstimate`, or None for an empty mask or a failed fit. `est_summary` returns None or `{"center": [3], "extent": [3] | None, "n_points", "landing" (truth), "err_norm" (truth)}`.
- `cam_record` calls `hybrid.ground_camera` and then `hybrid.molmo.point` again, which is a cache hit through the `Memo` and supplies Molmo's own latency. It returns `{"name", "hypothetical", "instances", "molmo", "point_mask", "chosen", "chosen_estimate", "text_top_estimate"}`:
  - `instances`: `[{"score", "px", "contains_point", "landing"(truth)}]`, sorted by score.
  - `molmo`: `{"point": [x, y] | None, "point_src" (2x pixel), "kind", "raw", "latency_s", "wall_s"}`.
  - `point_mask`: None or `{"score", "px", "landing"(truth)}`.
  - `chosen`: `{"source": "text_instance" | "point_mask" | "text_top", "instance_index", "flag", "px", "landing"(truth)}`.
  - `chosen_estimate` and `text_top_estimate`: an `est_summary` or None.
- `candidates(home)` takes `home = {cam: cam_record}`. Over the agentview and then the wrist record, it collects the chosen and then the text-top centres, deduplicated within `AGREE_M` (first kept). Each entry is `{"center": [x, y, z], "source": "<cam>:<key>", "landing"(truth)}`.
- `trigger_flags` is agent-visible only and returns `{"W", "X2", "X3", "X4", "D", "view_distance", "primary"}`:
  - `W`: some camera has a flag or `instance_index > 0`.
  - `X{d}`: the two chosen centres are more than d apart in the plane; `view_distance` is that distance, or None when a camera has no estimate.
  - `D`: another working object's merged xy is within `AGREE_M` of this one's.
  - `primary = W or X3 or D`.
- `adoption` returns `{"resolved", "adopted_view", "adopted_with", "n_views_used", "center": [x, y] | None}`. It walks the views in `order` and skips unavailable or missing ones. The first view whose `v["cam"]["chosen_estimate"]["center"]` lies within `tol` of a pool candidate is adopted, with the centre set to the pair's mean. A view that agrees with nothing joins the pool. A view without an estimate still counts toward `n_views_used`. A view also answers to its `same_as` name, but a pose is never taken twice. It uses no truth.
- `observe_object` uses the contract `observe_fn(cam_pos, cam_quat, h_ests) -> (reach dict with "available", frame_1x, frame_2x)`. The frames go into `keep` so their `id`s stay unique for the `Memo`. It returns `{"candidates", "views": [{"name", "cam_pos", "cam_quat", "c1", "c2", "same_as", "reach", "available", "hypothetical", "cam": cam_record}] (at most 11), "adoption": {... , "landing", "err_norm"}}`; the adoption's `landing` and `err_norm` are truth. Without candidates only the 7 family views are taken.
- `control_sampled` is `default_rng(stable_seed(layout_id, k, obj, "control")).random() < frac`.
- `measure_state_observe` requires `hybrid.molmo is memo` (else `ValueError`) and `grounders` to contain `"H"` and `"T"`. It returns one row per working object: `{**meta, "obj", "prompt", "truth_xy", "home": {cam: cam_record}, "conditions": {name: condition_summary}, "trigger", "observe": None | {"reason": triggered|control|no_centre, "candidates", "views", "adoption"}}`. The merged centre is H's when present, else T's.

## 6. `cap_pilot/amodal.py`

```python
HD_EDGES = (0.6, 2.0);  ELEV_EDGES = (50.0, 70.0);  ARMS = (0.0, 0.1, 0.2, 0.3, 0.4);  PAD_HALF_THICKNESS = 0.004
TOP_SLAB = 0.006;  TOP_VISIBLE_FRAC = 0.7;  FORBIDDEN_TOKENS = ("true", "truth", "err");  MIN_BAND_POINTS = 10
@dataclass
class ShapeFeatures:   # fields: H: float; D: float; hd: float; elev_deg: float; d_xy: tuple; cam: str; top_visible: bool
    def to_dict(self) -> dict:
def shape_features(points, center_xyz, cam_xyz, cam_name: str, table_top: float) -> ShapeFeatures:
@dataclass
class ContactObservation:   # fields: residual_u: float; du: float; D: float; gap_final: float; w_est_u: float; contact_at_start: bool;
                            #         w_all_u: float = 0.0; w_band_u: float | None = None
def contact_center_xy(contact: dict):
def observation_from_contact(contact: dict, c_raw_xy, points, f: ShapeFeatures, z_band=None):
def _guard_names(names, what: str) -> None:
```
- `shape_features`: `d_xy` is the unit horizontal direction from the centre to the camera. `D` is the 99th minus 1st percentile extent of the cloud's xy projected on `d`. `H` is the 99th-percentile z minus `table_top`, and `hd = H / D` (inf when D <= 1e-9). `elev_deg` is the camera elevation seen from the centre. `top_visible` holds when at least 3 points lie within `TOP_SLAB` of the top and span at least `TOP_VISIBLE_FRAC * D` along `d`.
- `contact_center_xy` returns `(centre_xy, u)` from the first pad to touch and `gap_final`, or None if no finger touched.
- `observation_from_contact` returns a `ContactObservation` or None. It refuses truth-named contact keys. `residual_u = (contact centre - c_raw_xy) . u` and `du = d_xy . u`. `w_est_u` is whichever of the whole-cloud width `w_all_u` and the width within the grasp band `w_band_u` (`z_band = (lo, hi)`, used only with at least 10 points) is closer to `gap_final`.

```python
class AmodalCorrector:
    def __init__(self, structure: str = "binned", signal: str = "contact", hd_edges=HD_EDGES, elev_edges=ELEV_EDGES, arms=ARMS,
                 clip=(-0.5, 1.0), min_du: float = 0.5, min_gap: float = 0.004, width_tol: float = 0.02, ridge: float = 1.0, seed: int = 0,
                 frozen: bool = False):
    def describe(self) -> dict:
    def key(self, f: ShapeFeatures) -> tuple:
    def coefficient(self, f: ShapeFeatures):
    def correct(self, center_xy, f: ShapeFeatures):
    def observe(self, f: ShapeFeatures, obs: ContactObservation) -> dict:
    def reward(self, f: ShapeFeatures, arm_info: dict, success: bool) -> dict:
    def state(self) -> dict:
    @classmethod
    def load(cls, d: dict) -> "AmodalCorrector":
```
- Arguments: `structure` is `binned | global | param` and `signal` is `contact | binary` (asserted). `frozen` blocks all updates.
- `key(f)` is `("all",)` for `global`. Otherwise it is `(hd bin, elevation bin)`: hd `"flat"` (< 0.6), `"medium"` (< 2.0) or `"tall"`; elevation `"low"` (< 50 deg), `"mid"` (< 70) or `"high"`. Serialised keys look like `"medium|low"`.
- `correct(center_xy, f)` returns `(xy ndarray(2), info)` with `xy = c_raw - k * D * d_xy` and `info = {"key": [..], "arm": int | None, "k", "n"}`. The binary signal Thompson-samples an arm from `Beta(alpha, beta)` per key.
- `coefficient(f)` returns `(k, n)`. Contact with `binned`/`global` gives the median of the key's `k_obs`, 0.0 when there are none. `param` gives `clip(a + b*hd, 0, 1)` from a ridge fit. `binary` gives the arm with the best Beta mean.
- `observe` returns `{"used", "reason", "k_obs", "k_before", "k_after", "n", "key"}`. Reasons: `frozen`, `signal_binary`, `weak_axis` (|du| < min_du), `no_object` (gap < min_gap), `width_mismatch` (|gap - w_est_u| > width_tol), or `ok`. On `ok` it appends `k_obs = clip(-residual_u / (D * du))` to `obs[key]`.
- `reward` returns the same dict plus `arm` and `success`. Reasons: `frozen`, `signal_contact`, `no_arm`, `ok`.
- `state()` returns `describe()` plus `obs` (`{"a|b": [[k_obs, hd], ...]}`), `alpha`, `beta`, `param` and `n_updates`. `load(state)` restores it. The harness writes it to `corrector_state.json`.
- `_guard_names(names, what)` raises `ValueError(f"truth-derived {what} are not allowed in the learner's input: {bad}")` when a lower-cased name contains one of `"true"`, `"truth"` or `"err"` as a substring (so `n_errors` is refused too). It is applied to the contact-dict keys in `observation_from_contact`, to the `ContactObservation` field names in `observe`, and to the `arm_info` keys in `reward`. It checks top-level names only.

## 7. `calibration.BinnedTable`, `predicates.PredicateEvaluator`, `perception_stats.cluster_bootstrap_mean`, `primitive.stable_seed`

```python
@dataclass
class BinnedTable:
    edges: dict                                  # feature -> sorted interior edges; bins are (-inf, e0), [e0, e1), ..., [e_last, inf)
    counts: dict = field(default_factory=dict)   # bin tuple -> [successes, total]
    prior: tuple = (1.0, 1.0)
    def bin_of(self, x: dict) -> tuple:
    def update(self, x: dict, y: bool) -> None:
    def global_rate(self) -> float:
    def predict(self, x: dict, fallback: str = "prior") -> tuple:
    @classmethod
    def fit(cls, edges: dict, rows, ys, prior=(1.0, 1.0)):
    def to_dict(self) -> dict:
    @classmethod
    def from_dict(cls, d: dict):
```
- `bin_of` is `tuple(bisect_right(edges[k], float(x[k])) for k in edges)` and raises `KeyError` if `x` lacks a feature. `update` adds `[int(bool(y)), 1]` to the bin, unweighted.
- `predict` returns `((s + a) / (n + a + b), n)` for the bin. An empty bin gives the prior mean, or `(global_rate(), 0)` when `fallback="global"`. `global_rate` is the same posterior mean pooled over all bins.
- `to_dict` returns `{"edges", "prior": [a, b], "counts": {"i,j": [s, n]}}`; `from_dict` inverts it. `fit` builds a table from `zip(rows, ys)`.

```python
THRESH = {"finger_object": 0.005, "hand_object": 0.005, "finger_table": 0.001, "hand_table": 0.005, "target_fit": 0.0,
          "release_object": 0.005, "limit_margin": 0.02}
DESCENT_HEIGHTS = (0.0, 0.01, 0.02, 0.03, 0.05, 0.07, 0.10)     # metres above the grasp TCP height, clipped at pregrasp
class PredicateEvaluator:
    def __init__(self, scene: Scene, kin: Kin, prim: Primitive):
    def evaluate(self, state: WorldState, obj: str, dest: Dest, heights=DESCENT_HEIGHTS) -> Evaluation:
    def diagnose(self, state: WorldState, target: str, dest: Dest, neighbors, place: Dest = P_REGION) -> dict:
def diagnose_from_candidates(cands: list) -> dict:
@dataclass
class Evaluation:   # fields: obj: str; dest: str; candidates: list; alive: list; best_idx: int | None; best_margin: float; transport_ok: bool;
                    #         transport_killers: list; wall: float   (+ property feasible = bool(alive) and transport_ok; summary() -> dict)
@dataclass
class CandidateEval:   # fields: idx: int; label: str; closing_angle: float; tcp: np.ndarray; per_object: dict; table: dict; target_fit: float;
                       #   reach_margin: float | None; hand_quat: np.ndarray | None; killers: list = field(default_factory=list); alive: bool = False;
                       #   margin: float = -np.inf; margin_objects: float = np.inf
```
- **How it judges.** It does not judge "placed" or "in basket". `evaluate` is an ex-ante feasibility test on whatever `WorldState` it is given (truth or estimate); it never reads the simulator's poses. For every grasp candidate it places the open gripper's geoms at the descent heights on a private `MjData` and takes `mj_geomDistance` to each other `MOVABLE` object and to the table.
- Killers are `("object", n)`, `("table", "table")`, `("target", "fit")`, `("reach", "grasp" | "limit")`. Transport checks IK at the destination for four yaw offsets (`("reach", "transport")`) and release clearance with the object attached (`("container" | "object", n)`, `("table", "release")`).
- `diagnose` returns `{"feasible", "alive", "best_margin", "transport_ok", "killers", "helpers", "candidates_by_helper", "situation"}`. `diagnose` returns `situation` as `capable` (best margin > 0.01), `boundary`, `transport_blocked`, `one_step` (relocating a neighbour to `place` via `prim.nominal_state` makes the target feasible) or `multi_or_infeasible`. `diagnose_from_candidates` returns the intermediate `capable | candidate_one_step | multi_or_infeasible`.
- **In-basket and placed tests that do exist:** `Primitive.dest_check(obj, dest, pos) -> bool` (Section 8; it takes any position, and the basket box is read live from the simulator) and `Scene.native_success()` (LIBERO `check_success()`, truth).

```python
def cluster_bootstrap_mean(values, groups, n_boot: int = 1000, seed: int = 0):     # cap_pilot/perception_stats.py
def stable_seed(*parts) -> int:                                                     # cap_pilot/primitive.py
```
`cluster_bootstrap_mean` resamples the unique `groups` with replacement `n_boot` times and returns `(mean, lo 2.5 %, hi 97.5 %)` as floats, or `(None, None, None)` for empty input. `stable_seed` is `zlib.crc32("|".join(str(p) for p in parts).encode()) & 0x7FFFFFFF`, independent of process and order.

## 8. `primitive.py`, `planner.py`, `collision.py`, `kinematics.py`

```python
@dataclass(frozen=True)
class Dest:   # fields: kind: str ("basket" | "region"); name: str ("G" | "P"); center_xy: tuple | None (region centre); half: float | None (region half size)
P_REGION = Dest("region", "P", (0.0, -0.30), 0.06);  G_BASKET = Dest("basket", "G", None, None)
CYL_CLOSING_ANGLES = (0.0, np.pi / 4, np.pi / 2, 3 * np.pi / 4);  BOX_OFFSETS = (0.0, 0.02, -0.02)
PAD_HALF_THICKNESS = 0.004                  # finger pad box half thickness along the closing axis (panda_gripper.xml)
@dataclass
class PrimitiveParams:   # fields, in order (exact text):
    # pregrasp_above_top: float = 0.10; transport_z_above_table: float = 0.28; basket_release_clearance: float = 0.03 (object bottom above the rim)
    # region_release_clearance: float = 0.01; fingertip_table_margin: float = 0.001; hand_object_clearance: float = 0.006; pad_overlap_margin: float = 0.004
    # close_steps: int = 15; contact_close_steps: int = 0 (> 0: slowed closing ramp with per-finger first-contact logging; 0 = the binary close)
    # release_steps: int = 15; release_sidestep: float = 0.01 (M-v3 side step); settle_steps: int = 20; min_finger_opening_after_close: float = 0.004
    # max_target_push_before_close: float = 0.03; lift_min_rise: float = 0.08; hold_drift_tol: float = 0.02; side_effect_tol: float = 0.05; topple_deg: float = 45.0
    # grasp_plan_budget_s: float = 4.0; transport_plan_budget_s: float = 3.0; return_plan_budget_s: float = 2.0; max_control_steps: int = 600
    # motion_tol: float = 0.01; motion_max_steps: int = 120; exec_noise_std: float = 0.003; carrot_step: float = 0.04; max_lag: float = 0.08
    version: str = "M-v4"   # v2: transport IK plain solver first; v3: touch-guided release side step + re-check after the ascent (the scene-2 runs); v4: region check requires the object to rest on the table
```

```python
class Primitive:
    def __init__(self, scene: Scene, kin: Kin, world: KinematicWorld, planner: Planner, params: PrimitiveParams):
    def execute(self, obj: str, dest: Dest, call_id: str, rng, plan_state: WorldState | None = None) -> CallRecord:
    def rollout(self, state: WorldState, obj: str, dest: Dest, seed: int) -> RolloutRecord:
    def dest_check(self, obj: str, dest: Dest, pos) -> bool:
    def nominal_state(self, state: WorldState, obj: str, dest: Dest) -> WorldState:
    def candidates(self, obj: str) -> list:                 # GraspCandidate(idx, label, closing_angle, offset_local): 3 box offsets | 4 cylinder angles
    def grasp_geometry(self, obj: str, obj_pose, cand: GraspCandidate):     # -> (tcp_grasp, tcp_pre, closing_angle)
    def grasp_height(self, obj: str) -> float:
    def is_box(self, obj: str) -> bool:                     # obj in scene.config.box_like
    def plan_grasp(self, state: WorldState, obj: str, q_start, seed: int) -> GraspPlan | None:
    def plan_transport(self, state: WorldState, obj: str, dest: Dest, q_start, rel, tcp_grasp_z: float, hq, seed: int) -> TransportPlan | None:
    def plan_return(self, state: WorldState, q_from, seed: int) -> PlanResult:
```
- **`execute`.** Planning uses `plan_state` (the agent's estimate, which should hold every movable) or else the true state; physics and every outcome check use the true simulator. `rng` (a `numpy.random.Generator`) adds N(0, `exec_noise_std` = 0.003) noise to every streamed waypoint and every move target. The planners are seeded by `stable_seed(call_id, "R"|"g"|"t"|"r")`.
- `execute` first runs `rollout` on the planning state (stored in `.rollout`), then the stages, stopping at the first failure. It opens the gripper after a failure in grasp_exec, lift, transport_plan or transport_exec.
- `rollout` is planning only (grasp, lift IK, transport, return; no physics) and returns `RolloutRecord(grasp_ok, transport_ok, return_ok, all_ok, candidate_idx, wall, n_checks, detail)`; `.d()` gives a dict.
- `dest_check` for the basket: `c, R, half = scene.contain_region(); size = abs(R @ half); lb[2] -= 0.01; all(lb < pos < ub)`. For the region: `|pos.xy - center_xy| < half` and `release.resting_on_table(z, table_top, height)`, i.e. `z <= table_top + height/2 + 0.015`. `nominal_state` returns the state after a perfect M with no physics.
- **Failure stages, in order:** `grasp_plan`, `grasp_exec`, `lift`, `transport_plan`, `transport_exec`, `release`, `return`. `failure_stage` is None on success. Plan-stage failures record the tried candidates in `detail`. Each stage's `ok` and detail:
  - `grasp_exec`: `opening=<Scene.finger_opening()> pushed=<target xy push>`; ok = opening > 0.004 and push < 0.03.
  - `lift`: `rise= drift=`; ok = rise > 0.08 and drift < 0.02.
  - `transport_exec`: `drift= steps=`.
  - `release`: `pos=[..] speed= sidestep= ascended=`; ok = `dest_check` and speed < 0.02, re-checked after an ascent.
  - `return`: `home_err= steps= in_dest=`.
  - All of these use true poses **(truth)**.

```python
@dataclass
class CallRecord:   # fields, in order (exact text):
    # call_id: str; obj: str; dest: str; success: bool; failure_stage: str | None; stages: list; candidate_idx: int | None; pre_poses: dict; post_poses: dict
    # pre_q: list; post_q: list; control_steps: int; sim_seconds: float; path_length_rad: float; plan_wall: float; n_ik: int; n_checks: int
    # side_effects: dict; toppled: list; off_table: list; rollout: dict; native_success: bool | None; version: str
    plan_poses: dict | None = None      # poses the call was planned on (estimate) when they differ from pre_poses
    contact: dict | None = None         # contact log of the slowed closing (contact_close_steps > 0): agent-visible fields plus truth_body
    def d(self):
```
- `stages` is `[{"name", "ok", "wall", "detail"}]` (`StageLog.d()`) for the stages reached. **(truth)** `pre_poses`, `post_poses` (`{name: [pos3, quat4]}` lists), `side_effects` (xy displacement of every other movable), `toppled` (tilt > 45 deg), `off_table` (z < table_top - 0.05) and `native_success`. `plan_poses` is the planning state in the same format, None without `plan_state`.
- Timing: `control_steps`, `sim_seconds = steps / 20`, `plan_wall` (summed planner wall time) and per-stage `wall`. `version` is `"M-v4"`.
- `contact` exists only when `contact_close_steps > 0`: `{"steps", "first_step": [t1|None, t2|None], "face_xy": [[x, y]|None x2], "truth_body": [..](truth), "truth_xy_at_close": [x, y](truth), "contact_at_start": [b, b], "u_xy": [ux, uy], "gap_final": pad gap - 2*0.004 (the gripper width on the object), "held_after_lift": finger_opening > 0.004 after the lift}`.

```python
@dataclass
class PlanResult:   # fields: path: list | None; method: str; n_checks: int; wall: float
def interpolate(q_from, q_to, res: float) -> list:
class Planner:
    def __init__(self, kin: Kin, world: KinematicWorld, step_res: float = 0.05, rrt_nodes: int = 3000, rrt_step: float = 0.3):
    def check_path(self, q_from, q_to, ctx: CheckContext) -> bool:
    def cartesian_path(self, tcp_from, tcp_to, quat, q_start, ctx: CheckContext | None, step: float = 0.01, quat_to=None) -> PlanResult:
    def plan(self, q_from, q_to, ctx: CheckContext, lift_z: float | None, budget_s: float, seed: int) -> PlanResult:
```
- `plan` tries, in order: goal check, straight line, via-lift, then RRT-Connect plus shortcut within `budget_s`. `method` is one of `goal_in_collision | straight | via_lift | rrt | rrt_fail`. `path` is a list of 7-vectors.
- `cartesian_path` builds a straight TCP line and solves velocity-cost IK per waypoint, accepting pos < 0.006, ang < 4 deg and a joint jump <= 0.3. It returns `cartesian`, or `cartesian_ik_fail@i/n`, `cartesian_jump@i/n` or `cartesian_collision@i/n`. `ctx=None` skips collision checks. `.n_checks` counts all checks.

```python
@dataclass
class CheckContext:   # fields: poses: dict (name -> (pos, quat_wxyz) for every movable object); attached: str | None = None; attached_rel: tuple | None = None
                      #   ((pos, quat) in the hand frame); ignore_objects: tuple = (); target: str | None = None (gripper contacts with it use eps_target);
                      #   finger_opening: float = 0.08; eps: float = 0.005; eps_table_finger: float = 0.001; eps_target: float = 0.0 (only penetration counts)
@dataclass
class CollisionResult:   # fields: free: bool; pairs: list = field(default_factory=list)   # (name1, name2, dist)
class KinematicWorld:
    def __init__(self, scene: Scene, kin: Kin):
    def check(self, q7, ctx: CheckContext) -> CollisionResult:
    def hand_pose_at(self, q7):
```
`check` poses its private copy of the model: the arm at `q7`, the fingers at `finger_opening`, every object in `ctx.poses`, and the attached object through `attached_rel`. It returns contacts closer than eps, skipping environment-environment and allowed robot pairs. An object missing from `ctx.poses` keeps its stale pose from the last query. Constants measured at construction: `FINGERTIP_BELOW_PAD`, `HAND_BOTTOM_ABOVE_TCP`, `HAND_HALF_LEN`, `HAND_HALF_W`.

```python
@dataclass
class IKResult:   # fields: q: np.ndarray; pos_err: float; ang_err_deg: float; ok: bool   (ok = pos_err < 0.005 and ang < 3 deg and within_limits)
class Kin:
    HAND_TO_TCP = 0.097   # metres from panda_hand origin to the pad centre along hand z (== MuJoCo gripper0_eef)
    SEEDS = [np.array([0.0, -0.161, 0.0, -2.445, 0.0, 2.227, 0.785]), np.array([0.0, 0.3, 0.0, -2.0, 0.0, 2.3, 0.785]),
             np.array([0.0, -0.161, 0.0, -2.445, 0.0, 2.227, -2.356])]
    def __init__(self, base_pos):
    def fk_hand(self, q7):
    def fk_tcp(self, q7) -> np.ndarray:
    def within_limits(self, q, margin: float = 0.02) -> bool:
    def ik_hand(self, pos, quat, prev=None, init=None) -> IKResult:
    def ik_tcp(self, tcp_pos, quat, prev=None, init=None) -> IKResult:
    @staticmethod
    def hand_quat_topdown(closing_angle: float) -> np.ndarray:
```
- `.base_pos` (3,) is `Scene.base_pos`; `.lower` and `.upper` are the 7 joint limits. `__init__` builds the pyroki context and warms up the JIT, which takes seconds. There is no `fk`: `fk_hand(q7)` returns `(hand pos, hand quat wxyz)` in the world frame and `fk_tcp` returns the hand position plus 0.097 m along hand z.
- `ik_*` take world-frame targets. With neither `prev` nor `init` they use the plain solver; otherwise the velocity-cost solver warm-started from `init` or `prev`.

## 9. `harness.py` and `scripts/run_online.py`

```python
PLANS = [("direct", []), ("prep_o1", [0]), ("prep_o2", [1])]
class Writer:   def __init__(self, path):   def write(self, rec):   def close(self):
def perturb_layout(layout: Layout, k: int, home_q: np.ndarray, config: SceneConfig = SCENE1):
def intended_object(obj: str, bodies) -> bool:
class Harness:
    ESTIMATED = ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1")   # fixtures (basket, ketchup) are known exactly
    def __init__(self, out_dir: str, gpu: str | None = None, video_every: int = 0, seed: int = 0, params: PrimitiveParams | None = None,
                 sigma_xy: float = 0.0, sigma_yaw: float = 0.0, perception=None, perception_view: str = "multiview", bias_xy: dict | None = None,
                 sam3_url: str = "http://127.0.0.1:8114", corrector=None, contact_close_steps: int = 0, scene: str = "scene1",
                 grounding: str = "text", molmo_url: str = MOLMO_URL):
    def run_layout(self, layout: Layout, k: int) -> list:
    def estimate(self, state: WorldState, rng, tag: str = "") -> WorldState:
    def perturb(self, layout: Layout, k: int):
    @staticmethod
    def dest_of(name: str):                  # "G" -> G_BASKET, else P_REGION
    def close(self):
```
- `Writer` appends JSONL: `open(path, "a")`, one `json.dumps` per `write` (numpy converted to lists and scalars), then flush.
- `perturb_layout` creates `rng = default_rng(stable_seed(layout_id, k))`. It jitters each layout pose by U(±3 mm) in x and y and U(±2 deg) in yaw, then applies `full_poses(poses, config)`. It returns `(poses {name: (x, y, yaw)} for all movables, robot_q = home_q + U(±0.005), rng)`. The returned rng is the executor's noise stream, shared in sequence by the three branches.
- `intended_object` is a **(truth)** diagnostic: true when the touched `*_main` bodies are all `f"{obj}_main"`.
- **Construction.**
  - Asserts, before building the scene, `not (corrector and bias_xy)` and `grounding in GROUNDINGS`.
  - Loads the scene config (`SCENES[scene]`) and calls `load_specs(cfg)`.
  - Builds `.scene = Scene(gpu, seed, config)`, `.kin`, `.world`, `.planner`, `.prim`, and sets `.gripper`, `.canonical` ({name: canonical_quat}), `.cfg`, `.corrector` and `.state_index` (set by the driver).
  - `contact_close_steps` overrides `params.contact_close_steps`.
- **`perception` argument.**
  - `None`: plan on the truth, or on truth plus N(0, sigma) xy and yaw noise for the working set.
  - `"sam3"`: builds `Sam3Client(sam3_url)`, and also `MolmoClient(molmo_url)` when `grounding != "text"`; either one failing `alive()` closes the scene and raises `PerceptionUnavailable`. Then `PoseEstimator(scene, client, grounder=build_grounder(grounding, client, molmo))`.
  - A callable `perception(scene)`: returns an object exposing `estimate_with_fallback(names, view)`.
- **`corrector`.** An `AmodalCorrector` or None. In `estimate()`, each usable estimate gets `e.center_raw = center.copy()`, then minus `bias_xy[name]` if given, then `e.shape = shape_features(points, center_raw, cam_xyz[principal_camera(e)], cam, table_top)`. With a corrector, `cxy, e.corr_info = corrector.correct(center_raw[:2], e.shape)` and `e.center = [cxy, center_raw z]`. After that come `estimate_to_state(..., fallback=_last_est or None, box_like=cfg.box_like)` and a `perception.jsonl` row.
- **Per state, `run_layout(layout, k)`.**
  - Sets `_working = cfg.ordered((target, *neighbors))`, calls `perturb`, then `scene.set_layout`. An invalid layout returns `[{"layout_id", "parent_id", "k", "invalid": True, "message"}]`.
  - `snap = scene.snapshot()`, then `s0 = estimate(world_state(), rng(stable_seed(id, k, "est0")), tag="<id>-<k>-est0")`. If an object fails, it returns three `{..., "plan", "invalid": True, "perception_failed": True, "failed_objects"}` records.
  - Writes ex-ante `prim.rollout` and `phi_cheap` / `phi_full` results to `rollouts.jsonl` and `features.jsonl`.
- **Per plan.** `scene.restore(snap)`; `calls = [(neighbors[j], "P") for j in prep_idx] + [(target, "G")]`. So `direct` is M(T, G), and `prep_o2` is M(neighbors[1], P) followed by M(T, G).
- **Per call `ci`.** `call_id = f"{id}-{k}-{plan}-{ci}"`. The planning state is `pstate = s0` (shared by the three branches) when `ci == 0`, otherwise a fresh `estimate(world_state(), ..., tag=call_id)`; it is None when not `noisy`, meaning plan on the truth. Then `rec = prim.execute(obj, dest_of(dn), call_id, rng, plan_state=pstate)` and `_learn(rec, obj, plan, ci)`; the call is written and the plan stops at the first failure. Afterwards the plan record is written, plus `corrector_state.json` when a corrector is set.
- **Records** all share `base = {layout_id, parent_id, variant, role_set, band, clearance, k, sigma_xy, sigma_yaw, state_index}`. There is no separate per-state record; per state there is one `rollouts.jsonl` row and the est0 `perception.jsonl` row.
  - `plans.jsonl`: `{**base, plan, success (all ok and no side-effect violation), raw_success, n_calls_attempted, calls, sim_seconds, control_steps, plan_wall, side_effect_violation, native_success, prep_success, target_attempted, target_success, failure_stage, failure_call, video, wall}`. The outcomes are truth.
  - `calls.jsonl`: `{**CallRecord.d(), **base, plan, call_index}`.
  - `rollouts.jsonl`: `{**base, "R": {"direct": {"initial"}, "prep_o1"/"prep_o2": {"prep", "nominal_target"}}, "R_wall_total"}`.
  - `features.jsonl`: `{**base, kind: initial_direct|initial_prep|nominal_target|actual_target, obj, dest, plan, phi_cheap, phi_full, phi_percep}`. `phi_percep` is `self_signals`, which is agent-visible.
  - `perception.jsonl`: `{tag, layout_id, k, state_index, view, info, estimates: {name: to_dict() + true_xy, err_xy, err_raw_xy, k_used, n_key, key, arm, k_true}}`. Of these, `true_xy`, `err_xy`, `err_raw_xy` and `k_true` are truth.
  - `learning.jsonl`: one row per call with a contact log, `{call_id, ..., key, k_before, k_after, n, used, reason, k_obs, residual_u, du, gap_final, w_est_u, w_all_u, w_band_u, contact_at_start, held_after_lift, success, failure_stage}`. It also carries truth columns: `true_residual_u`, `true_residual_u_pre`, `intended_object`, `k_true`, `err_raw_norm`.
  - Also written: `executor.json` (params, gripper, perception config, corrector `describe()`, objects).
- **Keeping truth out of agent inputs.**
  - The estimator sees only the RGB-D frames, rendered without segmentation.
  - `_learn` passes the learner `visible = {k: v for k, v in contact.items() if not k.startswith("truth")}`, then `observation_from_contact(visible, e.center_raw, e.points, e.shape, z_band=(zg - 0.015, zg + 0.015))`, then `corrector.observe(e.shape, obs)`; for the binary signal, `corrector.reward(e.shape, e.corr_info or {}, held_after_lift)`. Both learner entry points run `_guard_names`.
  - The estimate used is `_est0` for `ci == 0` and `_raw_est` otherwise.
  - Truth columns are written next to those inputs, never into them.
  - The remaining truth inputs to planning are the z, tilt and can yaw that `estimate_to_state` copies.

`scripts/run_online.py` main loop (pseudo-code with the real names):
```
a = ap.parse_args(); out = abspath(a.out); os.makedirs(out)
copy layouts.json and (splits_stratified.json or splits.json) -> splits.json, band_relabel.json, from --layouts-from; or --layouts (+ sibling splits.json)
lays = load(join(out, "layouts.json")); targets = set(a.targets.split(",")) if a.targets else None
jobs = [(l, k) for l in lays if targets is None or l.target in targets for k in range(a.perturbations)]
jobs = [jobs[i] for i in np.random.default_rng(a.order_seed).permutation(len(jobs))][: (a.limit or None)]
json.dump([{"state_index": i, "layout_id", "k"}], "order.json")
spec = CONDITIONS[a.condition]   # none/priv: None; binned/global/param: (structure, "contact"); bandit: ("binned", "binary")
if a.init_state: corrector = AmodalCorrector.load(json.load(open(a.init_state))); corrector.frozen = bool(a.frozen)
else:            corrector = None if spec is None else AmodalCorrector(spec[0], spec[1], seed=a.order_seed)   # --frozen ignored here
bias = json.load(open(a.bias_json)) if a.condition == "priv" else None
h = Harness(out, video_every=a.video_every, perception="sam3", corrector=corrector, bias_xy=bias, contact_close_steps=a.contact_close,
            sam3_url=a.sam3_url, scene=a.scene, grounding=a.grounding, molmo_url=a.molmo_url)
json.dump({condition, order_seed, n_states, contact_close, bias_json, scene, init_state, frozen, targets, grounding, molmo_url}, "run.json")
for i, (l, k) in enumerate(jobs):
    h.state_index = i
    recs = h.run_layout(l, k)          # est0 -> rollouts -> 3 branches from one snapshot; corrector learns inside, across states
    print(progress, ", ".join(f"{plan}={'OK' | 'x:' + failure_stage}"), k_summary(corrector))
h.close(); print("run done", a.condition, a.order_seed)
```
CLI flags (defaults in parentheses):
- Inputs: `--layouts-from` (None) or `--layouts` (None), exactly one of the two; `--out` (required); `--scene {scene1,scene2}` (scene1); `--init-state` (None); `--frozen` (flag); `--targets` (None; a comma list).
- Run setup: `--condition {bandit,binned,global,none,param,priv}` (required); `--order-seed` (0); `--perturbations` (3); `--limit` (0 = all); `--contact-close` (60); `--video-every` (0); `--bias-json` (`../../outputs/pilot/perception_a/bias.json` relative to `scripts/`).
- Servers: `--sam3-url` (http://127.0.0.1:8114); `--grounding {GROUNDINGS}` (text); `--molmo-url` (MOLMO_URL).

## 10. `scene.py`, `scenecfg.py`, `layouts.py`

```python
TASK_SUITE, TASK_ID = "libero_90", 47;  TABLE_TOP = 0.4368
HOME_Q = np.array([0.0, -0.161, 0.0, -2.445, 0.0, 2.227, 0.785])
MOVABLE = ["cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1", "ketchup_1", "basket_1"]    # scene 1; predicates.py uses it
@dataclass
class ObjectInfo:   # fields: name: str; joint_adr: int; body_id: int; geom_ids: list; canonical_quat: np.ndarray; rest_z: float; half_xy: np.ndarray; height: float
@dataclass
class WorldState:
    poses: dict                  # name -> (pos(3), quat_wxyz(4)) in world frame
    robot_q: np.ndarray
@dataclass
class LayoutCheck:   # fields: ok: bool; max_drift: float; max_tilt: float; message: str = ""
@dataclass
class Snapshot:      # fields: phys: np.ndarray; goal: np.ndarray | None; grip: np.ndarray; grip_cmd: float; timestep: int; cur_time: float
class Scene:
    def __init__(self, gpu: str | None = None, camera_size: int = 128, kp: float = 150.0, output_max: float = 0.10, seed: int = 0,
                 config: SceneConfig = SCENE1):
    def set_layout(self, poses: dict, robot_q=None, settle_steps: int = 40) -> LayoutCheck:
    def world_state(self) -> WorldState:
    def snapshot(self) -> Snapshot:
    def restore(self, s: Snapshot) -> None:
    def close(self) -> None:
    def finger_contacts(self) -> list:
    def pad_xy(self) -> list:
    def finger_opening(self) -> float:
    def object_pose(self, name: str):
    def contain_region(self):
    def native_success(self) -> bool:
    def step(self, delta7: np.ndarray, grip_cmd: float) -> None:
    def render(self, camera: str = "agentview", size: int = 384) -> np.ndarray:
```
- The constructor builds the LIBERO-90 task `config.task_id` with a `JOINT_POSITION` controller (kp 150, output_max 0.10, 20 Hz) and settles for 40 steps. Attributes: `.config`, `.movable`, `.sim`, `.model`, `.data`, `.robot`, `.control_freq = 20.0`, `.jadr`, `.finger_adr`, `.base_pos` ≈ (-0.51, 0.0, 0.42), `.hand_body`, `.table_top = 0.4368`, `.home_q = HOME_Q.copy()`, `.basket_rim_z` (between 0.55 and 0.62), `.objects` and `.frame_hook`.
- Other methods: `object_speed`, `tilt_deg`, `robot_q`, `hand_pose`, `set_grip_ramp`.
- `objects[name]` is an `ObjectInfo`. `body_id` is the MuJoCo body `f"{name}_main"`; `canonical_quat` is the wxyz orientation at layout yaw 0; `rest_z` is the body-centre z when resting; `half_xy` is (2,) at yaw 0. There is one entry per `config.movable`, fixtures included.
- `world_state()` returns `WorldState(poses={name: (pos ndarray(3), quat ndarray(4))} for every movable, robot_q (7,))`. These are TRUE poses, in the format used by `plan_state`, `CheckContext.poses` and `estimate_to_state`.
- `set_layout` takes `poses = {name: (x, y, yaw)}`; only the names given move, placed at z = rest_z + 0.002 with orientation `Rz(yaw) * canonical`. The arm goes to `robot_q` (default `home_q`), the gripper opens, and the scene settles for `settle_steps + 10` steps. `ok` requires drift < 3 mm, tilt < 3 deg, nothing fallen, and every object within 1 cm of its target xy.
- `snapshot()` / `restore()` are bit-exact: integration state, controller goal, gripper ramp, command and env counters. `close()` closes the env.
- `finger_contacts()` returns `[[body names touched by finger 1], [finger 2]]` (non-robot bodies, e.g. `"alphabet_soup_1_main"`, `"living_room_table_col"`), the tactile signal. `pad_xy()` returns `[xy1, xy2]`, the pad centres from kinematics. `finger_opening()` is qpos f1 - f2 (≈ 0.08 when open). `contain_region()` returns the basket site's `(centre (3,), R (3, 3), half size (3,))`.

```python
@dataclass(frozen=True)
class SceneConfig:   # fields: name: str; task_id: int; movable: tuple (free-joint bodies, fixtures included); fixtures: tuple (the basket); prompts: dict
                     #   (SAM3 prompt per graspable); box_like: frozenset; parking: tuple ((x, y) spots, name order); specs_json: str | None
    @property
    def graspable(self) -> tuple:
    def ordered(self, names) -> tuple:
SCENES = {"scene1": SCENE1, "scene2": SCENE2}
```
- `SCENE1`: task 47; movable `("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1", "ketchup_1", "basket_1")`; fixtures `("basket_1",)`; prompts `{"cream_cheese_1": "cream cheese box", "alphabet_soup_1": "alphabet soup", "tomato_sauce_1": "tomato sauce", "ketchup_1": "ketchup"}`; box_like `{"cream_cheese_1"}`; parking `((-0.30, -0.42),)`; specs_json None.
- `SCENE2`: task 51; movable `("alphabet_soup_1", "cream_cheese_1", "tomato_sauce_1", "ketchup_1", "orange_juice_1", "milk_1", "butter_1", "basket_1")`; fixtures `("basket_1",)`; prompts are the four above plus `"orange_juice_1": "orange juice", "milk_1": "milk", "butter_1": "butter"`; box_like `{"cream_cheese_1", "butter_1"}`; six parking spots; specs `cap_pilot/specs_scene2.json`.
- The basket name: there is no dedicated field. It is `fixtures[0] == "basket_1"`. `graspable` is the movable objects minus the fixtures. `ordered(names)` returns `names` in movable order, which fixes the estimator's random draws.

```python
@dataclass
class Layout:   # fields: layout_id: str; parent_id: str; variant: str; role_set: str; target: str; neighbors: tuple; poses: dict; band: str; clearance: float; seed: int
    def to_dict(self):
    @staticmethod
    def from_dict(d):
def load(path):
def load_specs(config: SceneConfig) -> dict:
def full_poses(layout_poses: dict, config: SceneConfig = SCENE1) -> dict:
def spec(name: str) -> ObjectSpec:
```
- `poses` is `{name: (x, y, yaw)}` for the target and its two neighbours. `variant` is `"A"` or `"B"`, `band` one of `blocked | tight | near | free`, and `role_set` one of `standard | swap | target:<name>`.
- `load(path)` returns `list[Layout]` from a `layouts.json`. `load_specs` activates the scene's measured `ObjectSpec(name, half_xy, height)` process-wide and returns `{**SPECS, **loaded}`.
- `full_poses` adds the parked graspables at `config.parking` (name order, yaw 0) and `basket_1` at `BASKET_XY = (-0.0077, 0.2545)`.
- Existing layout sets: `outputs/pilot/transfer_v2/layouts.json` (scene 1, 112 layouts: 96 `cream_cheese_1`, 16 `alphabet_soup_1`) and `outputs/pilot/transfer_scene2/layouts.json` (scene 2, 48 layouts: 12 each of ketchup, orange juice, milk, butter).

## 11. Scripts

`scripts/measure_marked_verify.py` (check 3 of the identity diagnosis):
```python
LETTERS = "ABCD";  TRUTH_TOL_M = 0.002;  DOUBT_KINDS = ("semantic", "lookalike", "nowhere")
SCALE = 2                     # the hybrid grounding's Molmo render: 1600 x 1024
RADIUS = 15                   # px of the marker disc on the 2x render (a can is ~120 px wide there)
OCCLUSION_M = 0.03            # a candidate whose projected pixel sees a surface more than this nearer than the candidate is occluded in that camera
WHICH = ("Some objects in this image are marked with white circles containing the letters {letters}. Which marked object is the {prompt}? "
         "Answer with the letter only, or answer 'none' if none of the marked objects is the {prompt}.")
VOCAB = ("Some objects in this image are marked with white circles containing the letters {letters}. The objects on the table are grocery items from this list: {vocab}. "
         "Which marked object is the {prompt}? Answer with the letter only, or answer 'none' if none of the marked objects is the {prompt}.")
YESNO = "One object in this image is marked with a white circle containing the letter {letter}. Is the marked object the {prompt}? Answer yes or no."
def ask(molmo: MolmoClient, rgb: np.ndarray, text: str, max_tokens: int = 16) -> tuple:
def parse_letter(text: str, used: str) -> str:
def parse_yesno(text: str) -> str:
def to_pixel(frame, p_world: np.ndarray) -> tuple:
def draw_markers(rgb: np.ndarray, marks: list, font) -> np.ndarray:
def verdict(letter: str, by_letter: dict, obj: str) -> str:
def select_rows(rows: list, own_sample: int, seed: int = 0) -> list:
```
- It reads `outputs/pilot/observe_<scene>/observe.jsonl`. `select_rows` keeps every doubt-kind row (by `observe_stats.kind_of` on H's truth landing) plus a seeded sample of correct estimates where `trigger.primary` fired.
- Per (layout, k) it re-renders the state (`perturb_layout`, `set_layout`, `capture` at 2x for `HOME_CAMS`). A row is marked invalid if the truth deviates by more than 2 mm.
- Candidates are `observe_measure.candidates(row["home"])`, each given a letter shuffled per row (`default_rng([seed, i])`).
- `to_pixel` returns `((u, v) | None, camera-axis depth z, rendered depth | None)`; it gives `(None, z, None)` when z <= 0.05 or the pixel falls outside the image. A candidate is occluded if `z - rendered > OCCLUSION_M`.
- `draw_markers` draws white discs of radius `RADIUS` with a 3 px black outline and the letter centred (DejaVuSans-Bold 24); `marks = [((u, v), letter)]`.
- With at least 2 marks it asks `which` and `vocab` (`vocab = ", ".join(sorted(set(prompts.values())))`). `yesno` marks only the candidate within `AGREE_M` of that camera's chosen estimate.
- `ask` sends one image plus text to `{molmo.url}/chat/completions` (temperature 0, `stop ["<|endoftext|>"]`). It returns `(text or "" on non-200, seconds)` and raises `PerceptionUnavailable` on a connection error. It needs a real `MolmoClient`, not a `Memo`.
- `parse_letter` returns the first standalone letter in `used` (case-sensitive `\b([..])\b`; an article "A" is matched). Otherwise it returns `"none"` (none / neither / no marked) or `"unparsed"`. `parse_yesno` matches a yes/no prefix of the stripped, lower-cased reply, else `"unparsed"`.
- `verdict` passes `"none"` and `"unparsed"` through; otherwise it returns `"own" | "nowhere" | "other"` from the picked candidate's **(truth)** landing. Output goes to `marked.jsonl` and `meta.json`; frames for up to `--save-frames` are saved.

`scripts/analyze_identity_cues.py` (checks 1 and 2, offline; Molmo is used only for the language prior):
```python
PRIOR_QUESTION = ("Here is a list of grocery product names: {names}. List every pair of names that denote similar kinds of product (same food category or use), "
                  "so that a shopper or a vision model might confuse one for the other. Answer as lines of the form: name1 | name2 | one-phrase reason. Then list no other text.")
def ask_text(url: str, text: str, max_tokens: int = 300) -> str:
def parse_pairs(text: str, vocab: list) -> list:
def language_prior(url: str, vocab_by_scene: dict) -> dict:
```
- `ask_text` sends a text-only chat request (`MOLMO_MODEL`, temperature 0, no image, no stop) to `url.rstrip("/") + "/chat/completions"`. It calls `raise_for_status()` and returns `choices[0].message.content`.
- `parse_pairs` reads lines of the form `a | b | ...`. It maps each name to a vocabulary entry (lower-cased, trailing "." stripped; exact or substring either way; the shortest hit wins) and returns sorted unique pairs `(a, b)` with a != b.
- `language_prior` asks one question per scene vocabulary, `PRIOR_QUESTION.format(names=", ".join(vocab))`. It caches the result in `outputs/pilot/identity_cues_prior.json` as `{scene: {"vocab", "raw", "pairs", "asked", "model"}}` and asks again only when the vocabulary changes.
- `main()` loads both scenes' `observe.jsonl`. It builds agent-visible features per row (`row_features`: X3, W, D, view_distance, n_cands, d_shape, name_prior, molmo_none_n, ...) and per camera (`cam_features`), with truth only in the labels (`kind_of`). It runs rule variants, small models and the "nowhere" decomposition, then writes `identity_cues_report.{json,md}`.

`scripts/measure_observe.py::make_observe_fn`:
```python
def make_observe_fn(scene, kin, world, est, true_state, canonical, box_like):
```
- It returns `observe(cam_pos, cam_quat, h_ests) -> (reach, f1, f2)`, matching the `observe_fn` contract in `observe_measure`. `ctx_true = CheckContext(poses=true_state.poses)` is built immediately.
- On the first call it caches `ctx = CheckContext(poses=estimate_to_state(true_state, h_ests, canonical, fallback=None, box_like=box_like)[0].poses)`. This is the planning state from the home H estimates; failed estimates keep their true pose as a placeholder, and z and tilt come from the truth.
- `reach = reachability(kin, world, cam_pos, cam_quat, ctx, ctx_true)`.
- If `reach["available"]`: `with PosedWristCapture(scene) as pw:` it captures `f1 = pw.capture(reach["q"], 1, est.W, est.H)` and `f2 = pw.capture(reach["q"], 2, ...)`.
- Otherwise: `with VirtualCamera(scene) as vc:` it captures `vc.capture(cam_pos, cam_quat, 1|2, est.W, est.H)` as a hypothetical view.
- `main` builds `Memo(sam3, molmo)`, `PoseEstimator(scene, memo)`, `HybridGrounder(memo, memo, scale=2)` and `grounders = {"H": hybrid, "T": TextGrounder(memo), "P2x": PointGrounder(memo, memo, rule="max_score", fallback="text", scale=2)}`. Per state it runs `perturb_layout`, `set_layout`, `memo.clear()` and both captures at 1x and 2x, then `measure_state_observe(..., make_observe_fn(...), control_frac)`. It refuses a non-empty `observe.jsonl`.

## 12. Test conventions

- **Running.** `pilot/run.sh pytest tests -q` runs the fast set; `PILOT_SLOW=1 pilot/run.sh pytest tests -q` adds the simulator tests and needs a GPU. Single files work too, e.g. `pilot/run.sh pytest tests/test_observe_measure.py -q`. Measured 2026-10-03: 269 collected, default run **218 passed, 51 skipped** in about 44 s.
- **How `run.sh` works.** It `cd`s into `pilot/`, then uses `env -i`, so only the variables it lists pass through: `HOME USER PATH PYTHONPATH=pilot:ASPIRE PYTHONUNBUFFERED=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 MUJOCO_GL=egl CUDA_VISIBLE_DEVICES MUJOCO_EGL_DEVICE_ID PILOT_GPU (default 1) TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1 PILOT_SLOW (default 0) XLA_PYTHON_CLIENT_PREALLOCATE=false JAX_PLATFORMS=cpu`. Python is `ASPIRE/aspire/sim/.venv-libero/bin/python`. Modes: `python <args>` runs `$PY "$@"`; `pytest <args>` runs `$PY -m pytest "$@"`.
- **Gating.** `pytest.ini` has `testpaths = tests` and the marker `slow: touches the simulator; run with PILOT_SLOW=1`. In `tests/conftest.py`, `pytest_collection_modifyitems` skips every item with the `slow` keyword unless `os.environ.get("PILOT_SLOW") == "1"`. Server tests also carry `skipif(not (PILOT_SLOW == "1" and Sam3Client().alive() [and MolmoClient().alive()]))`. The conftest also puts `pilot/` and ASPIRE on `sys.path`, so tests import each other as `from tests.test_grounding import ...` (there is no `__init__.py`). An autouse fixture `_reset_specs` calls `load_specs(SCENE1)` after each test.
- **Slow tests (51).**
  - Whole modules via `pytestmark = pytest.mark.slow`: `test_collision` 4, `test_scene` 5, `test_harness` 17, `test_planner` 1, `test_primitive` 10, `test_kinematics` 1.
  - Single `@pytest.mark.slow` tests: `test_observe` 3, `test_perception` 3, `test_perception_measure` 2, `test_predicates` 4 (its module-level name is the typo `pytestmark_slow`, so it is not applied), `test_grounding` 1.
- **Files.** `test_amodal`, `test_amodal_stats`, `test_bootstrap`, `test_calibration`, `test_collision`, `test_features`, `test_gate_report`, `test_geometry2d`, `test_grounding`, `test_grounding_measure`, `test_grounding_stats`, `test_harness`, `test_kinematics`, `test_layouts`, `test_methods`, `test_observe`, `test_observe_measure`, `test_observe_stats`, `test_perception`, `test_perception_measure`, `test_perception_stats`, `test_planner`, `test_predicates`, `test_primitive`, `test_release`, `test_scene`, `test_scenecfg`, `test_transfer_stats`.
- **`tests/test_grounding.py` fakes** (no scene, no server):
  - `_frames(W=64, H=48)`: agentview at t=(0.6, 0, 0.96) and wrist at (0.05, 0, 0.78), rgb zeros, depth 0.05, `K=intrinsics(45, W, H)`, `R_cv=eye(3)`.
  - `_FakeSam3(point_masks=True)`: one text block at rows and cols 10..20, score 0.3. Point masks are nested squares of half-size 1/3/8 px with scores 0.9/0.7/0.5. Calls are logged in `.calls`.
  - `_FakeSam3Instances(instances=True, point_masks=True)`: text blocks at cols 10..20 (score 0.6) and 40..50 (score 0.4), returned unsorted.
  - `_FakeMolmo({prompt: (xy|None, raw)})`: logs `.seen` and returns `PointAnswer(xy, raw, 0.01)`.
  - `_FakeMolmoByCamera({prompt: [(xy, raw) per camera]})`.
  - `_Resp(status, body)`: used with `monkeypatch.setattr(module.requests, "post", fake)`.
- **`tests/test_observe_measure.py` helpers.**
  - `_fr(W=64, H=48, depth=0.10)`: both cameras share one pose and a flat depth, so the two fake blocks are about 5 cm apart.
  - `_SlowMolmo(_FakeMolmo)`: adds a 0.03 s sleep per request.
  - `_setup(molmo)` returns `(Memo(_FakeSam3Instances(), molmo), PoseEstimator(scene=None, client=memo, prompts={...soup, sauce}, W=64, H=48), HybridGrounder(memo, memo, scale=2))`.
  - Also: `_truth(fr)`, `_META`, `_measure(molmo, working, control_frac, observe_fn=None, truth=None) -> (rows, memo, calls)`, `_agreeing_home()`, `_shifted(home, cam, dx, dz)`, `_timeless(x)` (drops `wall_s` and `latency_s`), and `_view(name, center, available, landing, same_as)`. The 2x frames are `_frames(128, 96)`.
- **Other fixtures and fakes.**
  - `test_amodal`: `box_cloud`, `contact_log` (agent-visible keys only), `feat`, `obs`.
  - `test_harness` (slow): fake estimators passed as `Harness(perception=lambda scene: ...)`, namely `_OffsetEstimator`, `_BiasedCloudEstimator`, `_DriftingCloudEstimator`. Each provides `estimate_with_fallback(names, view="multiview", frames=None)` and `mode`; `_OffsetEstimator` also sets `W`, `H`, `prompts` and `client`, which the harness reads with `getattr` defaults. Servers are patched with `monkeypatch.setattr(hz.Sam3Client, "alive", lambda self: True)`.
  - Module-scoped fixtures: `test_observe.sim` (scene-2 `Scene`, `Kin`, `KinematicWorld`, `cfg`), `test_predicates.ev`, `test_primitive.prim` / `prim2`, `test_scene.scene`, `test_collision.world`.
  - Scripts are tested with `runpy.run_path(path, run_name="__main__")` after `monkeypatch.setattr(sys, "argv", [...])` (`test_grounding_stats._script`), or with `ns = runpy.run_path(path); ns["main"]()` (`test_observe_stats._run_driver`).
