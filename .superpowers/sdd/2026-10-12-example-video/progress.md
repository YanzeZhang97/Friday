# Talk example (state standard-2026-027B k=2, agent v1.2 scene 1 Full) — ledger

All outputs under `outputs/pilot/example_027B2_video/` (git-ignored); scripts in this directory; everything CPU-rendered (osmesa), no GPU, no server.

| when (CDT) | what | file |
|---|---|---|
| 2026-10-12 15:17 | offline replay of the recorded decisions (same state, planning poses, call ids): both executions reproduce the run's stages, grasp candidate and outcome | `replay_027B2.py` → `process_agentview.mp4`, `process_two_cameras.mp4`, `process_wrist.mp4` (800x512, 34.5 s, real time) |
| 15:25 | re-rendered at the agent's capture aspect (800x512 video, 1600x1024 stills); the square version kept in `example_027B2_video_square/` | same |
| 15:33 | perception grid, whole 1600x1024 frames per cell; cropped version as `perception_grid_zoom.png` | `perception_figure_027B2.py` |
| 15:50 | third-person setup view with the two home cameras marked (symbol + frustum) | `setup_view_027B2.py` → `setup_view.png`, `setup_view_clean.png` |
| 16:20 | home-view grounding figure from the records (masks stood in by candidate silhouettes; points at the voted candidate) | `grounding_figure_027B2.py` → `grounding_home.png` |
| 16:45 | 2D-stage SAM3 figure: collect / draw split, zh + en labels; dry run without servers (truth outlines, map) | `sam3_2d_figure_027B2.py` → `sam3_2d_zh.png`, `sam3_2d_en.png` |

## Queued for after the LIBERO-Pro benchmark chain ends (user's decision 2026-10-12 ~16:50: both wait, no server use during the chain)

1. Benchmark analysis first (CPU): `analyze_bench_libero.py` over the four arms, results document.
2. Tell the user, then (servers = GPU use):
   - `pilot/run.sh python .../ground_home_live_027B2.py` → `grounding_live/`; then `grounding_figure_027B2.py --live outputs/pilot/example_027B2_video/grounding_live` → `grounding_home_live.png`.
   - `pilot/run.sh python .../sam3_2d_figure_027B2.py --collect --molmo --draw --lang zh` and `--draw --lang en` → `sam3_2d_zh.png`, `sam3_2d_en.png` (the dry-run files are overwritten; `sam3_2d/data.json` must be removed first or `--collect` refuses).
3. Labels for the 2D figure: the user said they should change; wording not yet given (defaults in `LABELS` of `sam3_2d_figure_027B2.py`).
4. Send the figures; note in the ledger.

## 2026-10-13 10:4x: the queued server-dependent figures, run after the benchmark chain (user's decision 2026-10-12 ~16:50 "等明天出图")

| time | what | result |
|---|---|---|
| 10:42 | `ground_home_live_027B2.py` (SAM3 + Molmo2 live on the recorded state's two home views; MuJoCo on CPU osmesa) | `grounding_live/` (masks, points, `grounding_live.json`); every reference contested in the re-run, as in the recorded belief (027B k=2: all three contested, two cameras voting different candidates) |
| 10:43 | `grounding_figure_027B2.py --live` | `grounding_home_live.png`; patched so a camera that voted by SAM3's top text score (no Molmo point) shows its instance instead of "None" |
| 10:43 | `sam3_2d_figure_027B2.py --collect --molmo --draw --lang zh`, then `--draw --lang en` (dry-run `data.json` moved to `data_dryrun_no_server.json`) | `sam3_2d_zh.png`, `sam3_2d_en.png` with real masks and points: home camera takes the alphabet-soup can for "cream cheese box" (121 mm off) and the ketchup for "tomato sauce"; wrist camera takes the cream cheese box for "alphabet soup" (100 mm off); panel titles wrapped to two lines (the third column was cut) |
| — | **labels still the user's call**: `NAMES` renders ketchup as 番茄酱瓶 and tomato sauce as 番茄酱罐, both "番茄酱" in Chinese; suggest adding the English name or using 番茄沙司罐 for the can | waiting for the user's wording |

## 2026-10-13 14:07: the two figures for the slides (user's request "2D 分割图和 3D 分割图，用英文标注")

| time | what | result |
|---|---|---|
| 14:07 | `sam3_2d_figure_027B2.py`: the map panels' titles wrapped to two lines (en and zh; the two English titles overlapped in the bottom row), `--draw --lang en` and `--draw --lang zh` from the saved `sam3_2d/data.json`, no server, CPU | `sam3_2d_en.png`, `sam3_2d_zh.png` |
| 14:08 | sent: `sam3_2d_en.png` (2D stage) and `perception_grid.png` + `perception_grid_zoom.png` (3D stage: every SAM3 mask lifted to a 3D box from depth, the run's recorded candidates and votes; already English, unchanged since 2026-10-12 15:38) | — |
| 14:20 | user: "图像分辨率也换成正常的" — the 2D figure's panels were a square crop around the table objects; `sam3_2d_figure_027B2.py --draw` now shows the whole 800x512 frames by default (`--crop` keeps the old zoom), image rows sized to the frame aspect, truth labels 9.5 pt; redrawn en + zh from the saved data, no server | `sam3_2d_en.png`, `sam3_2d_zh.png` (2220x1727); en sent |
| 18:12 | user: "有没有单图像版本…自己排版" — `--panels` added to both figure scripts (`sam3_2d_figure_027B2.py --panels --lang en`, `perception_figure_027B2.py --panels`): every grid cell as its own PNG at the frame's own aspect (2D: 1600x1024 from the 800x512 frames, with the in-image labels and again as `*_plain.png` without text; 3D: native 1600x1024 plus the `*_zoom.png` crop), the two top-down maps (1320x1320), the raw frames, and `captions.md` carrying the grid's titles and legend; the drawing code is now shared by grid and panels, and the four grid figures regenerated into scratch are pixel-identical to the delivered ones; CPU, no server | `panels/sam3_2d_en/` (6 panels + 6 plain + 2 maps + 2 frames), `panels/perception_3d/` (6 + 6 zoom + 2 frames); `panels_027B2.zip` (also holds the three grids) sent |
