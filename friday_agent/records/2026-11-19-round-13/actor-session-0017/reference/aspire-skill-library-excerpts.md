# Excerpts of ASPIRE's public skill library (reference material, not made in this project)

Source: ASPIRE (NVIDIA GEAR and collaborators), project page https://research.nvidia.com/labs/gear/aspire/ , section
"Skill Library Gallery" (#skills). The text below is cut from the data file the gallery loads
(`data/skill_library.json`, retrieved 2026-11-19; sha256 f8998ec0ea359acddeaf087ffaca8bde6029636d34e44c02333665a0ca215c3b; the file says it was
generated from "../ASPIRE learned-skills 7819e4e64466ef80d2d2513143cc94786b4ab6be + LIBERO public-library website-skills-20261012"). The project's code repository, NVlabs/ASPIRE, is under the
Apache License 2.0. Paper: arXiv 2607.00272.

What this file is. Four pieces of that library, chosen by the operator of this project because they concern how
candidates are made from an observed scene, how they are ranked by geometry, and how the solver filters them. Each
piece is verbatim; where the operator cut inside a piece the cut is marked. Other parts of the library were not
included.

What this file is not. It was written by another system, for other tasks, another harness and other scenes: its
helper functions (`quantile`, `summary`, `quat_multiply`, `base_frame`, `hop_transit`, ...) are its own and are not
defined here; its numbers, camera position, object names and thresholds are its own measurements and say nothing
about a scene of this project; its tool signatures are upstream's and may differ in detail from `api.md`, which is
what holds here. Nothing in it is a requirement of this project.


---

## Excerpt 1. From the card `libero-localize` ("Localize — SAM3 Prompting & Object Localization"; source file `website-skills-20261012/public-library/localize.md`)

## Full-Frame Depth Heightmap of a Fixture

**Trigger.** You need a fixture's top profile (slope, ledge, step, free space around it) and the
SAM mask alone does not show it. Observation only: 0 ticks, ≤ 5.4 s measured. Arm at home. The
crop box is relative to the fixture's cloud median.

```python
base = get_robot_state().base_frame
fixture = localize_object("<fixture prompt>", camera_name="agentview", target_frame=base).point_cloud.points
fx = quantile([p[0] for p in fixture], 0.5)
fy = quantile([p[1] for p in fixture], 0.5)
depth = get_observation().cameras["agentview"].depth_m
full = [[True] * len(depth[0]) for row in range(len(depth))]
cloud = mask_to_point_cloud(full, "agentview", target_frame=base)
cloud = crop_point_cloud(cloud, (fx - 0.25, fy - 0.20, -0.05), (fx + 0.20, fy + 0.20, 0.6))
cell = 0.015
top_z = {}
for p in cloud.points:
    key = (int((float(p[0]) + 2.0) / cell), int((float(p[1]) + 2.0) / cell))
    if key not in top_z or float(p[2]) > top_z[key]:
        top_z[key] = float(p[2])   # max z per 1.5 cm cell
```

[... cut here by the operator of this project: evidence from the library's own tasks ...]

**One table height from the map** (for manipulation.md's bar-height precondition): centre the crop
on the `"wooden cabinet"` cloud and take the 0.05 quantile of the per-cell max z,
`table_z = quantile(list(top_z.values()), 0.05)`. [...]

[... cut here by the operator of this project: evidence from the library's own tasks ...]

**Limits.** Observation only; it
has never decided a seed by itself.


---

## Excerpt 2. From the card `libero-grasp` ("Grasp — Code Template"; source file `website-skills-20261012/public-library/grasp.md`)

## Top-Down Grasp Among Tall Boxes Seen From One Camera: Shadow Occupancy + Yaw/Shift Search

**Trigger.** A top-down grasp of a small low object, with cartons or boxes taller than the hand's
lower edge within ~0.11 m along the finger axis, seen only from agentview. Use this instead of
*Top-Down Grasp Beside a Protruding Obstacle* when the obstacle is TALL. Symptom: the descent times
out with the EE stalled 7–9 cm above the object and the jaw ~0.012, or it slows to 72–92 ticks
instead of 25–27. Inputs:
- `cx, cy, top_z, top_pts`: the object's top face (points within 6 mm of the q95 z).
- `grasp_quat`: from *Minor-Axis Yaw*; `grasp_z`: from *Flat Box Grasp Depth*.
- `home_z`.
- `moved_xy`: the xy of objects removed before this grasp; `[]` if none.

On LIBERO the agentview camera sits at robot_base (1.12, 0, 0.54), so "behind a visible point" is −x.
Reach the stand-off from wherever the hand is with one move at transit height, in the searched
quaternion (73–109 ticks).

```python
w, x, y, z = grasp_quat
fx0, fy0 = 2.0 * (x * y - w * z), 1.0 - 2.0 * (x * x + z * z)   # finger axis, world xy
n0 = (fx0 * fx0 + fy0 * fy0) ** 0.5
fx0, fy0 = fx0 / n0, fy0 / n0
mjx, mjy = -fy0, fx0                                            # box major axis
along = [(float(p[0]) - cx) * mjx + (float(p[1]) - cy) * mjy for p in top_pts]
shift_max = max(0.0, 0.5 * (quantile(along, 0.95) - quantile(along, 0.05)) - 0.013)
depth = get_observation().cameras["agentview"].depth_m
scene = mask_to_point_cloud([[True] * len(depth[0]) for row in range(len(depth))], "agentview", target_frame=base_frame)
fronts = {}   # 1 cm y-bin -> set of 1 cm x-bins holding visible obstacle points
try:
    near = crop_point_cloud(scene, (cx - 0.20, cy - 0.20, top_z + 0.04), (cx + 0.20, cy + 0.20, home_z - 0.04))
    for p in near.points:
        if any(((float(p[0]) - ox) ** 2 + (float(p[1]) - oy) ** 2) ** 0.5 < 0.06 for ox, oy in moved_xy):
            continue
        key = int((float(p[1]) + 2.0) / 0.01)
        if key not in fronts:
            fronts[key] = set()
        fronts[key].add(int((float(p[0]) + 2.0) / 0.01))
except Exception:
    fronts = {}   # crop raises when nothing is above the object: every config is clear

def clearance(hx0, hy0, fx, fy):   # hand = centreline +-0.11 m; a visible point occupies the 6 cm behind it (-x)
    worst = 1.0
    for k in range(23):
        hx, hy = hx0 + (0.01 * k - 0.11) * fx, hy0 + (0.01 * k - 0.11) * fy
        yb = int((hy + 2.0) / 0.01)
        for key in (yb - 1, yb, yb + 1):
            for xb in fronts.get(key, ()):
                xc = xb * 0.01 - 1.995
                if hx > xc:
                    m = hx - xc
                elif hx < xc - 0.06:
                    m = xc - 0.06 - hx
                else:
                    m = -min(xc - hx, hx - xc + 0.06)
                worst = min(worst, m)
    return worst

best = None   # rows: deg, cos, sin, cos(half), sin(half)
for deg, c, s, hc, hs in ((0, 1.0, 0.0, 1.0, 0.0), (10, 0.98481, 0.17365, 0.99619, 0.08716),
                          (20, 0.93969, 0.34202, 0.98481, 0.17365), (30, 0.86603, 0.5, 0.96593, 0.25882)):
    for sign in ((1.0,) if deg == 0 else (1.0, -1.0)):
        for shift in (0.0, 0.01, -0.01, 0.02, -0.02, 0.025, -0.025):
            if abs(shift) > shift_max:
                continue
            m = clearance(cx + shift * mjx, cy + shift * mjy, fx0 * c - fy0 * sign * s, fx0 * sign * s + fy0 * c)
            rank = (0, deg / 10.0 + abs(shift) / 0.01, -m) if m >= 0.025 else (1, -m, 0.0)   # cheapest clear, else widest
            if best is None or rank < best[0]:
                best = (rank, quat_multiply((hc, 0.0, 0.0, sign * hs), grasp_quat), cx + shift * mjx, cy + shift * mjy)
grasp_quat, gx, gy = best[1], best[2], best[3]
open_gripper()
move_to_pose(Pose((gx, gy, top_z + 0.08), grasp_quat, base_frame), tolerance=0.02, max_steps=200)   # stand-off straight above
move_to_pose(Pose((gx, gy, grasp_z), grasp_quat, base_frame), tolerance=0.015, max_steps=150)       # vertical descent
close_gripper()
```

[... cut here by the operator of this project: evidence from the library's own tasks ...]

- The model came from a heightmap probe plus an offline fit over 30 labelled (seed, yaw) outcomes.
  The centreline + 6 cm shadow predicted 29/30; a W 0.045 hand rectangle mispredicted 4–5.
- Tick cost: the search 0; stand-off 38–40; descent 25–26.

[... cut here by the operator of this project: evidence from the library's own tasks ...]

**Limits.** One scene family. The verifier's seeds never had a negative 0° clearance, so this shows
transmission, not necessity. If nothing clears 2.5 cm, the widest configuration is taken, and it can
still be negative.


**Cutoff evidence (`libero_10_swap/task_7`, the cream cheese beside the ketchup).** The search applied scored
15/15; computed but not applied, 13/15. The 0.025 m acceptance line is MARGINAL there:
- accepted configurations clearing 0.019–0.030 m touched the ketchup on 3 of 4, and one lost the episode;
- ≥ 0.031 m was contact-free on 16/16 (proposer) and 6/6 (verifier).

Prefer configurations clearing ≥ 0.031 m when one exists; that threshold is untested as a code change.


---

## Excerpt 3. From the card `libero-grasp` ("Grasp — Code Template"; source file `website-skills-20261012/public-library/grasp.md`)

## Pitched Top-Down Grasp Near the Robot Base: Choose the Pitch by IK Joint Travel

**Trigger.** A top-down grasp of an object close to the robot base (LIBERO Panda, grasp point x
≲ 0.33 m in robot_base; seen from 0.24 to 0.33). There the straight-down IK at grasp height flips branch: one joint of
the grasp solution differs from the pre-grasp's by > 0.8 rad (joint 1 jumped 1.6–2.1 rad). Symptom:
the descent returns ok=False after 130–150 ticks, the hand stalls ~1 cm above the object displaced
2–3 cm sideways, and the jaw closes on nothing. Inputs:
- `DOWN`: the home quaternion.
- `pre_pos = (cx, cy, top + 0.10)`, `grasp_pos = (cx, cy, top - 0.035)`.
- `quat_multiply`: from *Minor-Axis Yaw*.

The gripper is open and empty. Then descend with *Descend Into a Tight Grasp in ≤ 3 cm IK Hops*,
close, and lift straight up with `grasp_quat`. For a rigidly held object that must land UPRIGHT
(a mug gripped by the rim), keep `grasp_quat` through the carry and the release. Blending back to
`DOWN` tilts the object by the pitch, 20–30° (`libero_10_swap/task_4`; the verifier kept `grasp_quat`
and passed 5/5, gap 2). A single carry move with the pitched hand timed out at 141–142 ticks, 0.3–1.2 cm
short, on 3/3 verifier seeds without hops. The release absorbed it (ticks, not seeds).

```python
PITCHES = ((0, 1.0, 0.0), (20, 0.9848078, 0.1736482), (30, 0.9659258, 0.2588190))  # (deg, cos(deg/2), sin(deg/2))
cur = get_robot_state().joint_positions["primary"]
best, best_cost = None, None
for deg, c, s in PITCHES:
    quat = quat_multiply((c, 0.0, s, 0.0), DOWN)   # about world +y: fingertips lean toward the robot, still close along y
    pre = solve_ik(Pose(pre_pos, quat, base_frame), seed_joints=cur)
    if not pre.ok:
        continue
    grasp = solve_ik(Pose(grasp_pos, quat, base_frame), seed_joints=pre.joint_positions)
    if not grasp.ok:
        continue
    cost = (max(abs(float(a) - float(b)) for a, b in zip(cur, pre.joint_positions))
            + max(abs(float(a) - float(b)) for a, b in zip(pre.joint_positions, grasp.joint_positions)))
    if best_cost is None or cost < best_cost - 0.05:   # prefer the earlier (smaller) pitch unless clearly cheaper
        best, best_cost = quat, cost
grasp_quat = DOWN if best is None else best
```

**Evidence.** `libero_10_swap/task_0` (alphabet-soup can near the base): 15/15, 5/5 unseen,
**49/50 held-out**, and a verifier reproduced 5/5.
- 20° was chosen at 0.38–0.49 + 0.44–0.58 rad of joint travel. 0° was flipped there (1.1–2.2 rad).
- A can at x ~0.5 keeps 0°.
- Without the 20/30° candidates: still 15/15, but 29 failed motion calls vs 0, and soup descents
  took 141–614 ticks vs 78–98.
- The 6 `solve_ik` calls cost 0 ticks.

[... cut here by the operator of this project: evidence from the library's own tasks ...]


---

## Excerpt 4. From the card `libero-transport` ("Transport — Motion Patterns"; source file `website-skills-20261012/public-library/transport.md`)

### Two Objects That Trade Sides: Place First the One Whose Target Is Farther From the Other Object

**Trigger.** Two pick-and-place pairs where each target lies on the far side of the other object's start (a crossing swap, e.g. "put the yellow and white mug on the left plate and put the white mug on the right plate" with the white mug starting on the left), and the objects are grasped off-centre (a mug rim grasp away from its handle), so the open outer finger reaches 4-5 cm beyond the object wall. Inputs, all measured at home with the gripper empty before the first pick: assign = [(object key, target side), ...] parsed from get_task_context().language; plate_by_side = {side: summary() dict with cx, cy} for the targets ("red and white plate" candidates, localize.md Left/Right); found = {object key: summary() dict with cx, cy} for the objects ("yellow and white mug" top-1, the white mug by elimination). In the sort key, t is one (gap, key, side) tuple of tasks. Cost: 0 ticks.

```python
def dxy(a, b):
    return ((a["cx"] - b["cx"]) ** 2 + (a["cy"] - b["cy"]) ** 2) ** 0.5

# first move the object whose target is FARTHER from the other object's start
tasks = []
for key, side in assign:
    other = [k for k, s in assign if k != key][0]
    gap = dxy(plate_by_side[side], found[other])
    tasks.append((gap, key, side))
tasks = sorted(tasks, key=lambda t: -t[0])
first, second = tasks[0], tasks[1]   # place found[first[1]] on plate_by_side[first[2]], then second
```

**Evidence.** libero_10_task/task_4 (two mugs crossing to opposite plates, 0.37-0.51 m carries): with the rule 15/15 dev (v00/v01) and 5/5 unseen; the rule chose the white mug first on 19/20 and the yellow first on unseen seed 70 (clearance 10.0 cm, passed). Reversed rule (v02): 14/15, seed 57 lost because the white mug's rim-grasp descent stalled on the already-placed yellow mug and the jaw closed empty (0.013). Clearance measured as the distance from the second grasp point to the first mug's landed rim centre minus its rim radius (0.048): with the rule 6.1-12.9 cm, reversed 2.6-10.6 cm; 2.6 cm stalled and 5.0 cm passed. The rule is a proxy for that clearance; a layout where the two disagree was not seen.

[... cut here by the operator of this project: evidence from the library's own tasks ...]

**Limit: near-ties.** The gap is a proxy for the clearance it stands for, and near a tie they disagree. On two
verifier seeds the two gaps differed by only 0.38 and 0.17 cm, and the reverse order had ~1 cm MORE estimated clearance
(8.7 vs 7.6 cm, 6.6 vs 5.7 cm). Both orders passed there. When the gaps differ by less than ~1 cm, the rule does not
decide; no tie-break has been tested.

**Variant — two objects into one basket: one drop spot each, taller object first.**
- `basket_points` is taken at home, before either grasp.
- `first_hang` / `second_hang` = the EE z right after each grasp descent minus that object's 0.02
  z-quantile before the grasp. **For a box found from the WRIST camera, use the full-frame table z
  instead of the mask's q02**: that q02 is the top face, and it would drop the release to rim height
  (verifier gap, `libero_10_swap/task_1`).
- The two-spot rule is load-bearing for a can + box (`libero_10_swap/task_7`: one shared spot 12/15, the
  cheese landed on the can's lid; a verifier ran two spots 5/5, spot_off 0.0327 = 0.2 × the rim band's
  y-extent, the first object on the side away from the second's approach). Order is not load-bearing
  (cheese first also 15/15). For two 3 cm flat boxes one shared spot also scored 15/15 (proposer,
  `libero_10_swap/task_1`; not re-run). Keep two spots.

[... cut here by the operator of this project: evidence from the library's own tasks ...]
