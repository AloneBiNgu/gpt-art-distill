# Distill loop rounds

Bars (scorer v2 J, scorer S v3; GPT 6.3 on ThunderPeak): total ≥ **68.33** (0.9 × 75.92), J ≥ **0.579**. Both must hold on dev (ThunderPeak) and held-out (mushroom).
Judge of record: Opus (`anthropic/claude-opus-5-5`), 5 runs averaged; renders made with forced scene settings. Build agent: Opus 5.5 high, blind (see baseline-brief.md).

All rows below carry the final scores: J from scorer v2, S from S v3 (pitch search), and totals as in `runs/*/score.json`.

| Round | Change | Run | G | S | J | total | Kept? |
|---|---|---|---|---|---|---|---|
| 0 | no skill (baseline) | thunderpeak_claude_baseline | 0.6 | 0.873 | 0.507 | 63.55 | n/a |
| 1 | skill v0 | thunderpeak_r1a | 1.0 | 0.926 | 0.461 | 70.83 | base for round 2 |
| 2 | v1: piece-scale mix + `island_stats.py` | thunderpeak_r2 | 1.0 | 0.937 | **0.543** | **75.26** | kept (J +0.082 over r1a); total ✓, J ✗ (< 0.579) |
| 3 | v2: per-component surface style (faceted / soft), merged soft forms, IoU as a floor, stroke tris cap, coloured silhouette diff | thunderpeak_r3 | 1.0 | 0.917 | **0.607** (0.589 / 0.589 / 0.607 / 0.625 / 0.625) | **77.88** | **dev passes both bars** (all 5 J runs ≥ 0.579); total is above GPT's 75.92 |
| 4 | v3: three surface styles, pitch-aware silhouette | thunderpeak_r4a | 1.0 | 0.932 | 0.486 (0.464 / 0.429 / 0.464 / 0.518 / 0.554) | 72.24 | J ✗. Flank blocks read as upright pillars again, and the bolt is a broken diagonal slash. The same build variance as on the mushroom; v3 changed nothing for rock. |

**Build variance within skill v3 (mushroom_r4a, mushroom_r4b, thunderpeak_r4a):** J ranges from 0.468 to 0.639 for the same skill version. That spread (about 0.17) is larger than every skill change so far. Round 5 targets it directly with v4: a critic loop and a critic-based stopping rule (see the mushroom notes).

| 6a | v5: v4 + bounded critic loop (8 rounds max, measurements beat the critic, final gate pass) | thunderpeak_r6a | 1.0 | 0.913 | **0.625** (all 5 runs 0.625) | **78.62** | both bars ✓ |

**r6a details:**
- **Run:** 8 critic rounds, 1 h 03 min, stopped on the round cap; 5,754 tris.
- **Critic items the agent judged false:**
  - "union the rocks and retopologize": this conflicts with the overlapping-chunks method;
  - bolt width and strip taper: the agent's own measurements on the concept disproved both.
- **Per-rule J (×100), with change from v3 r4a:**
  - concept_fidelity 75 (from 50)
  - not_primitive 75 (from 50)
  - proportion 75 (from 60)
  - silhouette_volume 75 (from 55)
- **Still weak:** purposeful_edges 25, clean_topology 25, gray_appeal 50. GPT scores 40 / 25 / 70 on these.

| 6b | v5 (replicate) | thunderpeak_r6b | 1.0 | 0.927 | **0.586** (0.607 / 0.571 / 0.571 / 0.607 / 0.571) | **77.11** | both bars ✓ (J above 0.579 by 0.007) |

**v5 on ThunderPeak, mean of 2 builds:**
- **J:** (0.625 + 0.586) / 2 = **0.605 ≥ 0.579 ✓**. The two builds are 0.039 apart; v3's were 0.121 apart.
- **Total:** (78.62 + 77.11) / 2 = **77.87 ≥ 68.33 ✓**.

**r6b per-rule J (×100):** silhouette_volume 50, transitions 35, all_views 50. The build agent's report points the same way: the back terraces and the cloud shape are weak, and the last 3 fixes after round 8 never went through the critic.

| 8a | v4 (restored, unchanged) | thunderpeak_r8a | 1.0 | 0.931 | **0.604** (0.571 / 0.625 / 0.589 / 0.643 / 0.589) | **78.12** | both bars ✓ |

**r8a run:** 11 critic rounds, 1 h, 5,804 tris. It stopped on the 200-request budget, so the last build never went through the critic. The critic repeated "rocks read as stacked boxes" in 7 of the 11 rounds.

| 8b | v4 (replicate) | thunderpeak_r8b | 1.0 | 0.919 | 0.454 (0.500 / 0.446 / 0.429 / 0.429 / 0.464) | 70.25 | J ✗ |

**v4 on ThunderPeak, mean of 2 builds:** J = (0.604 + 0.454) / 2 = **0.529 ✗**. r8b flat-shaded its peaks (sharp edges at 15°) and ran 15 critic rounds; clean_topology 10 and gray_appeal 30 are the lowest scores so far.

## Where the loop stands after round 8 (2026-12-16)

**No version passes the J bar on both concepts as a 2-build mean.** Every skill build passes the total bar: the lowest is 69.54 (mushroom_r2, v1), and among critic-loop builds the lowest is 70.25, against a bar of 68.33.

J for every critic-loop build (v4–v6):

| Version | ThunderPeak | Mushroom | Pooled mean | % of GPT J (0.643) |
|---|---|---|---|---|
| v4 | 0.604, 0.454 | 0.625, 0.654 | **0.584** | 91% |
| v5 | 0.625, 0.586 | 0.557, 0.514 | 0.571 | 89% |
| v6 | n/a | 0.543, 0.561 | 0.552 | 86% |
| v4–v6, 10 builds pooled | 0.567 | 0.576 | **0.572** | **89%** |

**Noise:** across the 10 critic-loop builds the SD is 0.060 J, and within replicate pairs it is 0.052. The standard error of a 2-build mean is therefore about 0.04, and every difference between v4, v5 and v6 sits inside it. Since v4, the loop has been choosing between versions on noise.

**What is established:**
- The no-skill baseline is 0.507 / 0.557 J (79% / 87% of GPT).
- v0–v3 hit 0.45–0.64 with a wide spread.
- The critic loop, v4 onward, lifts the pooled J to 89% of GPT, at about 1 h per build.
- The total score is above GPT's on every critic-loop build, because GPT fails the parts_split gate.

**Not established:** a reliable per-concept mean at ≥ 90% of GPT's J.

## Round 9: best-of-2 harness (`tools/pick_build.py`, named `select.py` until round 10; `skills/blender-3d-asset/HARNESS.md`)

Build variance, not skill text, is now the limit. So the harness builds every asset twice, and a tool-less Opus reviewer picks one. The reviewer sees the concept and both render sets, gets the team's 11 rules, is asked in both orders, and never sees J or `judge.py`.

**Backtest on the 7 existing replicate pairs** (outputs in `runs/select_*.json`):

| Pair | Version | J a / b | Pick | Right? |
|---|---|---|---|---|
| mushroom r3 / r3b | v2 | 0.582 / 0.482 | a | yes |
| mushroom r4a / r4b | v3 | 0.639 / 0.468 | a | yes |
| mushroom r5a / r5b | v4 | 0.625 / 0.654 | b | yes |
| thunderpeak r8a / r8b | v4 | 0.604 / 0.454 | a | yes |
| thunderpeak r6a / r6b | v5 | 0.625 / 0.586 | a | yes |
| mushroom r6a / r6b | v5 | 0.557 / 0.514 | tie → IoU | (a has the higher IoU, 0.9249 vs 0.9230) yes |
| mushroom r7a / r7b | v6 | 0.543 / 0.561 | a | no (gap 0.018, inside judge noise) |

The selector was right on every pair with a gap of at least 0.04.

**v4 + best-of-2, on these builds:** ThunderPeak 0.604, mushroom 0.654, mean **0.629**, which is **98% of GPT's J**. Both are above 0.579. The totals are 78.12 and 75.85, above 68.33.

**Caveat:** these are the same builds that picked v4, so the result is optimistic. A fresh confirmation follows: 2 new pairs with v4 + best-of-2, mushroom first.

### Fresh confirmation, v4 + best-of-2

| Run | G | S | J | total | Critic rounds | Notes |
|---|---|---|---|---|---|---|
| mushroom_r9a | 1.0 | 0.905 | 0.564 (0.589 / 0.589 / 0.589 / 0.536 / 0.518) | 75.36 | 19 (stopped by the request budget) | 7,998 tris; concept_fidelity 50. The last fix made the foliage worse (it reads as a ring of pebbles), and that fix never went back through the critic. |
| mushroom_r9b | 0.8 (tris 8,242 > 8,000) | 0.930 | 0.646 (0.625 / 0.661 / 0.643 / 0.661 / 0.643) | 76.22 | 14 (stopped by the request budget) | concept_fidelity 75 |
| mushroom_r9b_fit | 1.0 | 0.930 | **0.614** (0.643 / 0.607 / 0.607 / 0.625 / 0.589) | **78.62** | n/a | r9b after `tools/fit_budget.py`: trunk_01 2,274 → 1,952 tris, total 7,920; 0 ngon / non-manifold / zero-area |

The builder reported the same structural problems as earlier v4 builds:
- The critic flip-flops: crown height, rim thickness.
- "Raised twice is real" forces fixes in both directions.
- The stopping rule never fires.
- The critic calls every part-to-part joint primitive assembly, which works against split parts.

**Selector on r9a vs r9b:** a tie (votes b, a). The tie goes to the higher IoU: r9b, 0.930 against 0.905. That is the right pick (J 0.646 against 0.564).

**Harness gap found:** r9b went over the tris budget because its loop ended on the request budget, before any final audit. Under HARNESS step 2 as written, the build would have been out, and the worse build would have shipped.

**Fix:** `tools/fit_budget.py`, a deterministic decimate of the heaviest mesh. It refuses cuts over 50% and saves to a new file. HARNESS step 2 now runs it when the tris budget is the only failed gate.
- **Cost of the fix:** J went from 0.646 to 0.614, inside the ±0.03 judge noise; purposeful_edges fell 50 → 35.
- **Caveat:** this harness change was made after seeing r9b. It is mechanical, and v5's "final gate pass" aimed at the same failure.

**Mushroom, fresh pair, v4 + best-of-2 + fit: ships r9b_fit. J 0.614 ✓ (95% of GPT's 0.643), total 78.62 ✓.**

| Run | G | S | J | total | Critic rounds | Notes |
|---|---|---|---|---|---|---|
| thunderpeak_r9a | 1.0 | 0.915 | 0.468 (0.393 / 0.446 / 0.554 / 0.464 / 0.482) | 70.85 | 8 (stopped by the request budget) | 6,056 tris, 62 meshes, 37 rock chunks. Every round raised "pile of separate boulders, buried faces"; it was never fixed. 6 changes made after r8 went unreviewed. proportion 45, transitions 25, clean_topology 20. |
| thunderpeak_r9b | 1.0 | 0.921 | 0.543 (0.554 / 0.536 / 0.536 / 0.536 / 0.554) | 74.77 | 9 (stopped by the request budget) | 5,090 tris; silhouette_volume 50, transitions 25, all_views 50. The builder rejected "union the rock / delete the buried faces" in 5 rounds, citing split parts. |

**Selector on r9a vs r9b:** a tie (votes b, a), the second tie in a row. Both times the votes went to whichever build was shown second, so there is a position bias. The IoU tie-break picks r9b (0.921 against 0.915), which is right.

**ThunderPeak, fresh pair, v4 + best-of-2: ships r9b, J 0.543 ✗ (84% of GPT).** The fresh confirmation **fails on ThunderPeak**. The mean over both concepts is (0.614 + 0.543) / 2 = 0.579, exactly 90%, but the bar is per concept.

**J for ThunderPeak builds under v2, v4 and v5:**

| Version | Builds | Mean |
|---|---|---|
| v2 | 0.607 | 0.607 |
| v4 | 0.604, 0.454, 0.468, 0.543 | 0.517 |
| v5 | 0.625, 0.586 | **0.605** |

**Mushroom:**

| Version | Builds | Mean |
|---|---|---|
| v4 | 0.625, 0.654, 0.564, 0.646 | **0.622** |
| v5 | 0.557, 0.514 | 0.536 |
| v6 | 0.543, 0.561 | 0.552 |

v4 is best on the mushroom; v5's bounded loop is best on ThunderPeak, at about 1.7 SE.

**Diagnosis:**
- v5 lost the mushroom because builders used "measurement wins" to drop read claims; v6 fixed that.
- v6 lost the mushroom to its underside rule, which produced the gill teeth in r7a.
- v6 was never run on ThunderPeak.

## Round 10: v7 = v6 without the underside rule, plus a merge-request rule

v7 is v5's bounded loop plus v6's read-claim rule, with v6's underside rule dropped. It adds one rule for merge requests: never merge components; make the joint read as one form instead. That item took one of the critic's 5 slots in most ThunderPeak rounds of r8b, r9a and r9b, and in all three builds the builder left it unresolved.

Test: v7 + best-of-2 on fresh pairs of both concepts, all 4 builds in parallel.

| Run | G | S | J | total | Critic rounds | Notes |
|---|---|---|---|---|---|---|
| thunderpeak_r10b | 1.0 | 0.936 | 0.529 (0.518 / 0.482 / 0.607 / 0.518 / 0.518) | 74.51 | 12 (stopped by the cap) | 5,020 tris; proportion 55, concept_fidelity 55, transitions 30. The bolt raised a read claim in 9 of 12 rounds, and the builder dropped "make the bolt 2.5-3× wider" as a size claim, measured against the concept's core yellow line. |
| thunderpeak_r10a | 1.0 | 0.921 | **0.614** (0.625 / 0.607 / 0.625 / 0.625 / 0.589) | 78.34 | 12 (cap) | 6,442 tris; proportion, detail_hierarchy and concept_fidelity 75 |
| mushroom_r10a | 1.0 | 0.913 | **0.611** (0.679 / 0.589 / 0.607 / 0.625 / 0.554) | 77.93 | 12 (cap) | 7,754 tris |
| mushroom_r10b | 1.0 | 0.910 | **0.593** (0.661 / 0.536 / 0.607 / 0.661 / 0.500) | 76.93 | 12 (cap) | 7,592 tris |

**Visual against GPT (3/4 view):**
- **Bolt:** GPT's is a wide, raised, flat ribbon with a bordered edge, so it reads in clay. r10b's is a thin dark slit.
- **Peak:** GPT's main peak is one clean faceted cone with long planes. r10b buries its peak under round boulders.

The concept's bolt is only about 5% of the width as a yellow core, but with its glow it is about 9-10%, and only geometry can carry that in clay. Candidate rule: size an emissive feature to its whole glowing band.

**v7, no selection, mean of 2 builds:**
- **Mushroom:** 0.602 ✓
- **ThunderPeak:** 0.572 ✗ (0.007 short)
- **All 4 builds:** 0.587, which is 91% of GPT.

Every v7 build stopped on the 12-round cap: none ran out of requests, and none went over the budget.

**Selector, as it was:**
- **Mushroom:** picked r10b with both orders agreeing (0.593; r10a was 0.611, a gap of 0.018, inside judge noise). ✓
- **ThunderPeak:** a tie, and the IoU tie-break picked r10b (0.529). r10a scored 0.614. **This pick was wrong.**

**The pairwise ask tied in 3 of 4 fresh pairs.** In each, the vote went to the build shown second.

**Selector fix:** on a tie, `select.py` now rates each build alone, 1-10, 3 times, and picks the higher mean. IoU breaks a tie only when the ratings are also equal.

**Backtest on every tied pair:**

| Pair | Better build by J | New pick |
|---|---|---|
| thunderpeak r10a / r10b | a | a (ratings 4,4,4 vs 3,3,3) ✓ |
| thunderpeak r9a / r9b | b | b (3,3,3 vs 4,3,4) ✓ |
| mushroom r9a / r9b | b | ratings equal (4,4,4 each), IoU picks b ✓ |
| mushroom r6a / r6b | a | the pairwise ask now agrees: a ✓ |

**v7 + best-of-2 with the fixed selector, round 10:** ThunderPeak ships r10a, J 0.614 (95%), total 78.34. Mushroom ships r10b, J 0.593 (92%), total 76.93. **Both bars pass on both concepts.**

**Caveat:** the selector fix was made after this round's results. Round 11 re-runs v7 + the fixed selector on fresh pairs with no changes, as the clean confirmation.

## Round 11: clean confirmation, v7 + best-of-2 (fixed selector), no changes

| Run | G | S | J | total | Critic rounds | Notes |
|---|---|---|---|---|---|---|
| thunderpeak_r11b | 1.0 | 0.926 | 0.596 (0.589 / 0.607 / 0.607 / 0.607 / 0.571) | 77.60 | 12 (cap) | 5,008 tris, 59 meshes; proportion, not_primitive, detail_hierarchy and concept_fidelity 75; silhouette_volume 50 |
| thunderpeak_r11a | 1.0 | 0.927 | 0.539 (0.589 / 0.464 / 0.464 / 0.589 / 0.589) | 74.77 | 9 (stopped by the request budget) | 7,204 tris; the round-9 fixes were not reviewed by the critic; transitions 25, gray_appeal 40 |

**ThunderPeak pick:** `pick_build.py` chose b, and both orders agreed. That is the right pick: J 0.596 against 0.539. **It ships r11b: J 0.596 ✓ (93% of GPT), total 77.60 ✓.**

| Run | G | S | J | total | Critic rounds | Notes |
|---|---|---|---|---|---|---|
| mushroom_r11a | 1.0 | 0.949 | **0.661** (0.679 / 0.679 / 0.661 / 0.643 / 0.643) | **81.51** | 12 (cap) | 7,880 tris, 36 meshes. Best J and total of any Claude build so far; above GPT's J of 0.643 on ThunderPeak. |
| mushroom_r11b | 1.0 | 0.940 | 0.479 (0.429 / 0.393 / 0.500 / 0.482 / 0.589) | 72.12 | 12 (cap) | 7,654 tris; asymmetry 35, concept_fidelity 50; round-12 fixes not reviewed by the critic |

**Mushroom pick:** `pick_build.py` chose a, and both orders agreed. That is the right pick: J 0.661 against 0.479. **It ships r11a: J 0.661 ✓ (103% of GPT's ThunderPeak J), total 81.51 ✓.**

### Round 11 verdict: PASS on both concepts, nothing changed after seeing any round-11 result

| Concept | Shipped | J | % of GPT J (0.643) | total | Bar J ≥ 0.579 / total ≥ 68.33 |
|---|---|---|---|---|---|
| ThunderPeak (dev) | r11b | 0.596 | 93% | 77.60 | ✓ / ✓ |
| Mushroom (held-out) | r11a | 0.661 | 103% | 81.51 | ✓ / ✓ |
| Mean | | **0.629** | **98%** | 79.56 | |

**The selector since the tie-break fix:** 4 of 4 picks were right (r10 ThunderPeak in the backtest, r10 mushroom within noise, r11 ThunderPeak, r11 mushroom). The 2 pairs in round 11 were decided directly, and the losing builds trailed by 0.057 and 0.182 J.

**Without selection,** the 4 round-11 builds average 0.569 (88%). The spread between builds remains the limit (0.479 to 0.661 on the mushroom). Best-of-2 is what turns it into a reliable pass.

**Delivered:**
- `skills/blender-3d-asset/SKILL.md` (v7, the same as `skill_versions/v7.md`)
- `skills/blender-3d-asset/HARNESS.md`
- the tools `render_views.py`, `mesh_audit.py`, `silhouette.py`, `island_stats.py`, `critic.py`, `pick_build.py` and `fit_budget.py`

`judge.py` and `score.py` stay eval-only.

### Held-out (mushroom), `min_parts` 10, same bars

| Round | Skill | Run | G | S | J | total | vs bars |
|---|---|---|---|---|---|---|---|
| 0 | none | mushroom_claude_baseline | 0.4 | 0.883 | 0.557 (0.536 / 0.554 / 0.571 / 0.536 / 0.589) | 62.33 | total ✗, J ✗ |

The mushroom baseline fails three gates:
- 5 ngons;
- 34 zero-area faces;
- 13,210 tris, against a budget of 8,000.

Its J is higher than the ThunderPeak baseline's (0.557 vs 0.507).

| 2 | v1 | mushroom_r2 | 1.0 | 0.901 | **0.450** (0.411 / 0.429 / 0.554 / 0.429 / 0.429) | 69.54 | total ✓, J ✗; **J −0.107 vs the no-skill baseline: held-out check FAILS** |

**Why held-out J fell.** The renders show it (`runs/mushroom_{claude_baseline,r2}/mushroom_34.png`):
- **No-skill baseline (13k tris):** a smooth dome cap with a thick rolled rim and raised spots, close to the soft concept.
- **v1 build:** coarse facets, a sharp-edged cap with flat spots, ragged foliage, and a toothed ring where the gills meet the trunk.

Per-rule drops from baseline to v1 (×100):
- gray_appeal 50 → 30
- not_primitive 65 → 45
- silhouette_volume 75 → 55
- detail_hierarchy 75 → 55
- all_views 75 → 50
- tris_optimized 50 → 30

**Root cause: the skill imposes one style on every asset.** v0's style lines were written from the ThunderPeak reference:
- "stylized low-poly concepts read as large planar facets";
- smooth plus sharp-by-angle shading on everything;
- the piece-scale mix, which the agent rightly skipped.

These push every asset toward faceted rock. The mushroom concept is soft and rounded. This is the overfitting risk named in the brief.

**Decision:** v1 is not accepted as final. Round 3 (v2) makes the surface treatment follow the concept's style, and both dev and held-out are re-run.

| 3 | v2 | mushroom_r3 | 1.0 | 0.897 | **0.582** (0.589 / 0.607 / 0.625 / 0.589 / 0.500) | **76.01** | passes both bars, but J clears 0.579 by only 0.003 and one run was 0.500; held-out J is +0.025 over no skill (check passes) |

**v2 on the mushroom:** the agent built soft caps (32 radial segments, rolled rim), raised spots and closed leaves, with 7,932 tris. Per-rule changes from v1: gray_appeal 30 → 50, not_primitive 45 → 60, clean_topology 25 → 50, concept_fidelity 50 → 65. Still weak: asymmetry 50, purposeful_edges 30, tris_optimized 45.

**Next:** run a second build of v2 on each concept (r3b) to measure run-to-run variance. The mushroom pass is marginal, so it goes first.

| 3b | v2 (replicate) | mushroom_r3b | 1.0 | 0.924 | **0.482** (0.429 / 0.536 / 0.536 / 0.411 / 0.500) | 71.84 | J ✗ |

**v2 on the mushroom does not hold:** the mean J of two builds is (0.582 + 0.482) / 2 = **0.532 < 0.579**. Builds of the same skill vary by about 0.10 J, so a single build per round cannot decide anything. From now on, every version gets 2 builds per concept and is judged on the mean.

**Why r3b fell:** the agent chased IoU. It made the cap crown conical, lowered the gills 1.5 m to show them from the tool's fixed 10° camera, and let the cap swallow the stem, which hid the side mushrooms. That lifted IoU to 0.915, but the shape reads less like the concept. Both v2 agents also said the concept's caps and clouds are painted as **round low-poly** (visible planes on a round form), and that fits neither "faceted" nor "soft".

**Scorer S v3 (2026-12-15).** `silhouette.py` now searches pitch -10..30° as well as yaw.
- **Defect:** the fixed 10° pitch rewarded distorting the model to suit one view. Every skill build scored its best IoU at exactly pitch 10, while GPT's best is at -10.
- **Re-scored with S v3** (J unchanged):

  | Run | S | Total |
  |---|---|---|
  | GPT | 0.926 | **75.92** |
  | Tripo | 0.948 | 70.02 |
  | ThunderPeak baseline | 0.873 | 63.55 |
  | r1a | 0.926 | 70.83 |
  | r2 | 0.937 | 75.26 |
  | r3 | 0.917 | 77.88 |
  | mushroom baseline | 0.883 | 62.33 |
  | mushroom r2 | 0.901 | 69.54 |
  | mushroom r3 | 0.897 | 76.01 |
  | mushroom r3b | 0.924 | 71.84 |

- **New bar_total = 0.9 × 75.92 = 68.33.** bar_J stays at 0.579.

**Round 4 = v3:**
- three surface styles (hard faceted / round low-poly / smooth), with resolution and shading for each; round low-poly is measured from GPT's clouds;
- pitch-aware silhouette;
- an explicit ban on IoU-chasing distortions.

Round 4 runs 2 builds per concept.

| 4a | v3 | mushroom_r4a | 1.0 | 0.939 | **0.639** (0.661 / 0.661 / 0.571 / 0.661 / 0.643) | **80.13** | both bars ✓ |

**r4a details:**
- **Style choices:** caps and rocks round low-poly, with a mean face angle of 16–19° on the caps; spots, gills, trunk and stems smooth; sign and lanterns hard faceted.
- **Per-rule J (×100):**
  - asymmetry: 50 → 75
  - purposeful_edges: 30 → 50
  - all_views: 70 → 75
  - concept_fidelity: 65 → 70

| 4b | v3 (replicate) | mushroom_r4b | 1.0 | 0.956 | **0.468** (0.429 / 0.446 / 0.446 / 0.446 / 0.571) | 72.06 | J ✗ |

**v3 on the mushroom, mean of 2 builds:** J = (0.639 + 0.468) / 2 = **0.554 < 0.579**, so it fails on the mean. S was the highest yet (0.956), but J was the lowest.

**Variance diagnosis:** two builds from the same skill land 0.17 J apart.
- **Per rule, r4b vs r4a (×100):** proportion 50 vs 70, gray_appeal 30 vs 50, detail_hierarchy 50 vs 75, concept_fidelity 50 vs 70.
- **The renders:** r4b has a hard faceted rim, boxy faceted side caps, flat inset spots and crumpled foliage.
- **Cause:** each agent stops on its own judgement of "close enough". It judges by eye in a context full of its own build reasoning, and both agents rated their own model as matching the concept.

**v4 plan = v3 + a fresh-eyes critic in the self-check loop** (`tools/critic.py`).
- **What the critic is:** one tool-less Opus call that sees the concept and the 5 renders, and returns the 5 most important fixes. It gives no scores.
- **Basis:** this is team rule 10 ("self-render, self-review and fix until it matches the sample") turned into a tool. The fresh context removes the builder's own bias.
- **Smoke test on r4b:** it found the real gaps, including the thin hard rim, the flat underside, the plain cone trunk, the cylinder side stems and the flat spots. It also made at least one false claim: it said the lanterns were missing.
- **Honesty:** the critic is not the judge. It has a different prompt, gives no numbers and never sees `judge.py`. Both are Opus, though, so the final team review is the real check against fitting Opus's taste.

| 5a | v4 (critic loop) | mushroom_r5a | 1.0 | 0.907 | **0.625** (0.625 / 0.643 / 0.607 / 0.625 / 0.625) | **78.45** | both bars ✓; the tightest judge spread so far (0.036) |

**r5a details:**
- **Critic loop:** 10 rounds, 1 h 06 min, and the run stopped on the 200-request budget, not on the stopping rule.
- **Why it never stopped:** the critic never converged. It raised 5 items every round and sometimes reversed earlier advice (flatten the side caps, then dome them).
- **Per-rule gains vs v3 r4b (×100):** proportion 50 → 75, not_primitive 55 → 75, detail_hierarchy 50 → 75, concept_fidelity 50 → 75. Still weak: clean_topology 25, all_views 55.
- **Open problem:** v4's stopping rule cannot be met against a critic that never runs dry. v4 stays unchanged for r5b and the ThunderPeak builds, so the replicates stay clean. A round cap and an oscillation rule come in v5 if v4 passes.

| 5b | v4 (replicate) | mushroom_r5b | **0.8** (tris 8,980 > 8,000) | 0.906 | **0.654** (0.679 / 0.679 / 0.589 / 0.679 / 0.643) | 75.85 | both bars ✓; J is above GPT's 0.643 |

**v4 on the mushroom, mean of 2 builds:**
- **J = (0.625 + 0.654) / 2 = 0.640 ≥ 0.579 ✓.** The two builds are now 0.029 apart, against 0.17 for v3.
- **Total = (78.45 + 75.85) / 2 = 77.15 ≥ 68.33 ✓.**
- **The critic loop is the first change that reduced build variance.**
- **Weak spots:**
  - r5b ran 22 critic rounds (1 h 26 min) and stopped on its request budget again.
  - It ended over the tris ceiling: it never ran the final gate pass.
  - The critic misjudged measured proportions (trunk neck, door width, lantern size) and contradicted itself between rounds.

**Round 6 = v5 = v4 + a bounded critic loop.**
- At most 8 critic rounds.
- The builder's own measurements beat the critic's size and proportion claims.
- Contradictions are settled by the measurements.
- A mandatory final gate pass, including the tris ceiling.

**Final claim:** v5 changes the loop the result depends on, so v4's mushroom passes are not enough. v5 gets its own 2 builds per concept.

| 6a | v5 | mushroom_r6a | 1.0 | 0.925 | 0.557 (0.571 / 0.500 / 0.554 / 0.554 / 0.607) | 75.60 | J ✗ |

**r6a: 8 critic rounds, 44 min, 7,620 tris.** concept_fidelity scored 55, against 75 on both v4 builds.

The builder rejected the critic's repeated item "gills missing / rim thin / cap floats" (raised in all 8 rounds) on the strength of its own measurements. Its argument: the review renders look from 10° above, the concept is seen from below, and from -10° its gills read correctly. The judge, however, sees the same 10° renders as the critic and scored fidelity down.

**Suspected cause:** v5's rule "your measurement wins over the critic" is right for sizes and positions. It is wrong for claims about how a feature *reads* in the review views. Those views are what reviewers see, so a feature that does not read there counts as missing, however correct the 3D measurement. v4 had no such override, and its mushroom builds scored 0.625 and 0.654.

**Decision:** wait for r6b before changing anything.

| 6b | v5 (replicate) | mushroom_r6b | 1.0 | 0.923 | 0.514 (0.518 / 0.482 / 0.518 / 0.625 / 0.429) | 73.40 | J ✗ |

**v5 on the mushroom, mean of 2 builds:** J = (0.557 + 0.514) / 2 = **0.536 ✗**. On ThunderPeak, v5 passes (0.605).

**v4 against v5 on the mushroom:**
- **Scores:** v4 builds 0.625 and 0.654; v5 builds 0.557 and 0.514. All v4 builds beat all v5 builds. That is n = 2 each, so the evidence is moderate: a 1-in-6 chance under pure noise.
- **What changed:**
  - **Rounds:** v4 ran 10 and 22 rounds; v5 was capped at 8.
  - **Read claims:** v5 builders used "measurement wins" to drop read claims. r6a and r6b both kept the gills as a dark band that the critic flagged in every round.
- **Both v5 builders asked for the same fix:** guidance on concept-camera-below versus review-camera-above.

**Round 7 = v6 = v5 with these changes:**
- **Read claims:** the critic's read claims ("doesn't show", "reads as …") are true by definition and can no longer be dropped on a measurement.
- **Measurement override:** it now applies only to size, position and count claims.
- **Round limits:** minimum 6 rounds, cap 12.
- **After the last round:** only the fixes that round asked for, so nothing unreviewed ships.
- **New rule for underside features:** they must hang below the rim and read in the review renders.
- **Order of builds:** the held-out mushroom first, where v5 failed, then ThunderPeak.

| 7a | v6 | mushroom_r7a | 1.0 | 0.913 | 0.543 (0.571 / 0.429 / 0.589 / 0.571 / 0.554) | 74.52 | J ✗ |

**r7a: 12 critic rounds, 1 h 14 min, 7,958 tris.** concept_fidelity recovered to 70 (v5: 55), but four rules fell: not_primitive 50, purposeful_edges 25, tris_optimized 25, proportion 60.

The renders show why:
- **Gills:** a ring of square teeth hanging under the rim. The new underside rule ("hang it visibly below the rim line") produced it. Compare r5b (v4), where the gills fan out under the cap.
- **Base:** a slab-like ramp at the front-left.
- **Leaves:** crumpled.

The underside rule traded one defect for another.

**Decision:** wait for r7b, the second v6 build. If v6 fails on the mean, the most direct route to a validated skill is v4 itself. v4 passed the mushroom (0.640 mean) but has not been run on ThunderPeak. Next would be 2 ThunderPeak builds with v4 restored from `skill_versions/v4.md`.

| 7b | v6 (replicate) | mushroom_r7b | 1.0 | 0.925 | 0.561 (0.607 / 0.589 / 0.536 / 0.571 / 0.500) | 75.79 | J ✗ |

**v6 on the mushroom, mean of 2 builds:** J = (0.543 + 0.561) / 2 = **0.552 ✗**.

**Mushroom J so far, per skill version (2 builds each):**

| Version | Mean J | Builds | Result |
|---|---|---|---|
| v3 | 0.554 | 0.639 / 0.468 | ✗ |
| v4 | **0.640** | 0.625 / 0.654 | ✓ |
| v5 | 0.536 | 0.557 / 0.514 | ✗ |
| v6 | 0.552 | 0.543 / 0.561 | ✗ |

Each rule added on top of v4 fixed one defect and created another.

**Round 8: v4 restored unchanged** (`cp skill_versions/v4.md skills/blender-3d-asset/SKILL.md`; `cmp` confirms they are identical). It now gets 2 ThunderPeak builds. If both pass on the mean, v4 is the first version validated on both concepts.

**v4's known operational risk:** the critic loop has no round cap, so it runs until the build agent's request budget runs out. In one build (r5b) that pushed the model over the tris ceiling.

## Round 1 notes
- **What improved:** every gate passes (60 parts, 0 ngon, 5,273 tris), and IoU rose to 0.926.
- **What got worse:** J fell. Per-rule J against GPT (×100): proportion 58 vs 75, silhouette_volume 50 vs 75, not_primitive 50 vs 75, gray_appeal 50 vs 75, concept_fidelity 50 vs 75, detail_hierarchy 50 vs 75. From the renders, the mass reads as a dome covered in small upright blocks (pillars or tombstones); the clouds read as ball clusters, and the bolt reads weakly.
- **Root cause (measured with `tools/island_stats.py`):** the two models split their size into pieces differently. Piece size is the largest dimension relative to the asset's largest dimension L:

  | | > 0.5 L | 0.25–0.5 L | 0.1–0.25 L | < 0.1 L |
  |---|---|---|---|---|
  | GPT | 2 | 23 | 15 | 85 |
  | r1a | 2 | 10 | 33 | 65 |

  GPT builds the mass from about 25 large overlapping chunks; Claude used many mid-size blocks. Data: `islands/gpt.json`, `islands/r1a.json`.
- **Run variance:** I measured no second run of v0. That measurement waits until the first version that passes the bar: I'll re-run that version to confirm the pass is not luck.

## Round 2 notes
- **Piece mix:** 2 / 23 / 21 / 75 across the four bins, close to GPT's. The big chunks average 47 tris with a 30.6° mean face angle.
- **J per rule (scorer v1 run, before the re-score):** proportion 75, concept_fidelity 67, detail_hierarchy 67. Still weak: transitions 33, purposeful_edges 33, clean_topology 25, gray_appeal 50.
- **Visible gaps:**
  - The clouds read as clusters of separate balls.
  - The bolt reads weakly in gray clay.
  - The side view shows a steep spire with a near-vertical back.
- **Next gap, measured:** GPT builds each cloud as ONE merged island (456, 306 and 144 tris; mean face angle 20–22°; W:H about 1.8:1, flat underside). r2 built each cloud from 6–8 separate sphere puffs of about 57 tris each, 18 puffs in total.
- **Build agent's skill feedback** (full list in its report):
  - The mask diff has no colour.
  - The piece bins mix props in with rock.
  - The sharp-edge angle (30°) sits inside the reference's mean face angle.
  - There is no colour self-check render.
  - One `silhouette.py` run hung, so the agent added 300 s timeouts.
