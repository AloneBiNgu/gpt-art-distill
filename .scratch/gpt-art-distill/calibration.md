# S1 scorer calibration (ThunderPeak)

## Scorer v2 (2026-12-15): supersedes the tables below

**Two render-input defects, found while scoring round 2.** `render_views.py` inherited each `.blend`'s own scene settings:
- The GPT/Tripo file uses the colour look `AgX - Medium High Contrast`, while the Claude files use `None`. GPT and Tripo were therefore judged on higher-contrast renders.
- The round-2 file has no world, so its renders came out on a transparent background.

**Fix:** `render_views.py` now forces the background (world colour 0.0509, opaque) and the colour management (AgX, look None, exposure 0, gamma 1). Every run dir was re-rendered with it.

**J protocol change:** `runs=5` instead of 3, for every model. Round 2 showed a spread of 0.16 over 3 runs, so 3 runs were too few. The old judge files are kept as `judge_v1_unforced_render.json`.

| Model | G | S | J runs (5) | J mean | total |
|---|---|---|---|---|---|
| GPT 6.3 | 0.8 | 0.886 | 0.661 / 0.589 / 0.643 / 0.661 / 0.661 | **0.643** | **74.73** |
| Tripo | 0.4 | 0.909 | 0.661 / 0.661 / 0.679 / 0.679 / 0.679 | **0.671** | 68.83 |
| Claude baseline | 0.6 | 0.865 | 0.500 / 0.554 / 0.482 / 0.518 / 0.482 | **0.507** | 63.31 |

**Ranking still holds:** Tripo 0.671 ≥ GPT − 0.03 = 0.613, and GPT 0.643 > Claude baseline 0.507.

**New bars:** `bar_total` = 0.9 × 74.73 = **67.26**, `bar_J` = 0.9 × 0.643 = **0.579**.

**Gate result:** fx-verifier PASS. The new code renders GPT and r2 pixel-identically to the committed PNGs, and every setting left to the .blend is identical across all blends.

**Known small bias, left as is:** the cavity effect's SSAO distance is 0.2 world units, and the GPT and Tripo models are about 3× larger than the Claude ones. When the verifier scaled the distance to match model size, the r2 render changed by a mean of 2.4/255. That is well inside the judge's noise of about ±0.07 J per call. Fixing it would mean re-judging every run, and it is not worth that.

**Held-out (mushroom) `min_parts` = 10**, fixed before any mushroom run: main cap, main trunk, 2 side mushrooms, sign, 2 lanterns, 3 small mushrooms. Foliage and pebbles are not counted.

## v1 tables (historical)

Scorer: `tools/silhouette.py` (S), `tools/judge.py` (J), `tools/score.py` (G, total = 100 × (0.2G + 0.3S + 0.5J)).
Run dirs: `.scratch/gpt-art-distill/runs/thunderpeak_{gpt,tripo,claude_baseline}/` (each holds `run.json`, `audit.json`, the 5 renders, `silhouette.json` + mask PNGs, `judge.json`, `score.json`; older judge files are kept as `judge_*_v0_tris.json` and `judge_cheap.json`).

## Result (judge of record: Opus, `judge_run`)

| Model | G | S (IoU, best yaw) | J run 1 | J run 2 | J run 3 | J mean | J spread | total | team |
|---|---|---|---|---|---|---|---|---|---|
| GPT 6.3 (`01_Vault`) | 0.8 | 0.886 (−5°) | 0.643 | 0.661 | 0.679 | **0.661** | 0.036 | **75.62** | 90 |
| Tripo (`tripo_part`) | 0.4 | 0.909 (0°) | 0.679 | 0.643 | 0.679 | **0.667** | 0.036 | **68.59** | 92 |
| Claude baseline (`thunderpeak`) | 0.6 | 0.865 (−5°) | 0.518 | 0.571 | 0.518 | **0.536** | 0.054 | **64.74** | — |

Gates failed: GPT `parts_split` (1 object); Tripo `nonmanifold0`, `zeroarea0`, `tris_budget` (17,801 tris); Claude baseline `ngon0` (348 ngons), `parts_split` (5 objects < 8).

**Ranking: holds.**
- Tripo J 0.667 ≥ GPT J − 0.03 = 0.631.
- GPT J 0.661 > Claude baseline J 0.536, a margin of 0.125, more than 2× the largest spread.

**Spread:** max 0.054 (Claude baseline) > 0.05, so the loop averages 3 J runs (`judge_run` default `runs=3`).

**Bars (from GPT):** `bar_total` = 0.9 × 75.62 = **68.06**, `bar_J` = 0.9 × 0.661 = **0.595**. The Claude baseline (64.74, 0.536) is below both.

## Judge used and why

**Fallback used: the Opus judge.** `judge_run` runs a fresh `omp -p --model opus --no-tools --no-session` in the temp dir, so the repo context does not leak in. It asks the same 12 questions, one session per run, sequentially. The cheap eval `judge()` is kept as `cheap_judge_run` for reference only.

| Judge / version | GPT J (runs) | Tripo J (runs) | Claude J (runs) | Tripo ≥ GPT − 0.03 | GPT > Claude |
|---|---|---|---|---|---|
| cheap `judge()`, v0 (tris count in prompt) | 0.667 (0.679 / 0.625 / 0.696) | 0.589 (×3) | 0.679 (0.643 / 0.696 / 0.696) | fail | fail |
| Opus, v0 (tris count in prompt) | 0.679 (×3) | 0.643 (×3) | 0.536 (×3) | fail (by 0.006) | pass |
| cheap `judge()`, v1 (images only) | 0.631 (0.589 / 0.661 / 0.643) | 0.661 (×3) | 0.583 (0.589 / 0.571 / 0.589) | pass | pass on the mean, but the 0.048 margin is inside GPT's 0.071 spread: GPT's worst run (0.589) ties Claude's best (0.589) |
| **Opus, v1 (images only), judge of record** | **0.661** | **0.667** | **0.536** | **pass** | **pass (margin 0.125)** |

v0 → v1, the one change made during calibration, before the loop: the judge prompt no longer gives the triangle count, and `tris_optimized` is judged from wireframe density alone. Reasons:
- the brief's J inputs are the concept and the 5 renders only;
- the tris count is already the G gate `tris_budget`, so v0 counted it twice.

The questions are now fixed in `tools/judge.py` and must not change during the loop.

On v1 the cheap judge passes the ranking only on the mean; single runs can tie GPT with Claude. Opus separates them clearly, so Opus is the judge of record.

## Caveats

- **Totals disagree with the team on Tripo vs GPT** (68.59 vs 75.62; the team gives 92 vs 90). Tripo loses on gates G: open/bowtie verts, zero-area faces, 2.2× the tris budget. This is the "gates disagree with the team" risk in the brief. Calibration checks only the J ordering, and that holds.
- **S separates the models only weakly** (0.865–0.909). The concept mask counts the soft ground shadow as foreground (`BG_DIST` 0.04 is needed to keep the white clouds on the cream background), which widens the base slightly for every model alike.
- **`parts_split` needs `min_parts` in `run.json`.** This is the concept's distinct-component count: 8 for ThunderPeak (rock body, 3 clouds, bolt, sign, 2 lanterns). The mushroom run needs its own count set before scoring.
- **Opus v0 gave identical answers on all 3 runs; v1 varied by one level on some questions.** The spread is therefore coarse, in steps of 1/56 ≈ 0.018.
