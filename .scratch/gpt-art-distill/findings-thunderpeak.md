# ThunderPeak: GPT 6.3 vs Tripo (baseline audit)

Source: `C:/Users/LAP14771/Downloads/ThunderPeak_Source6.3VTRIPO.blend`
Data: `thunderpeak_audit.json` (tools/mesh_audit.py), renders in `renders/` (tools/render_views.py).
Team verdict: both models are usable as generated; Tripo is rated slightly better because it is split into components.

| Metric | GPT 6.3 (`01_Vault_and_summit`) | Tripo (`tripo_part_*`) |
|---|---|---|
| Objects | 1 | 44 |
| Loose islands | 125 | 105 in total (1-8 per part) |
| Tris | 6,632 | 17,801 |
| Faces | 1,616 quad + 3,400 tri, 0 ngon | 17,515 tri + 143 quad (one part), 0 ngon |
| Boundary (open) edges | 0 | 1,467 across 36 of 44 parts |
| Non-manifold edges / verts | 0 / 0 | 0 / 168 bowtie verts across 6 parts |
| Zero-area faces | 0 | 34 |
| UVs / materials | none / none | none / none |
| Shading | smooth + sharp edges, custom normals | custom normals on 40 parts, "Smooth by Angle" geometry-nodes modifier on 38 |

## Findings

1. GPT's mesh is the cleaner and cheaper of the two: watertight, has quads, and uses 37% of Tripo's tris.
2. The "cannot be split" problem comes from how GPT's script finished, not from its modelling. The file has collections `02 · Cloud banks` … `06 · Golden sedge`, all empty, and everything sits in one object in `01 · Mountain`. GPT planned per-component collections, then joined the parts into one object. The 125 closed islands are those components fused together.
3. What Tripo has that GPT lacks is the output structure (separate parts). Its geometry is worse: open shells, degenerate faces, more tris, almost no quads.
4. Neither model has UVs or materials. These are needed before any texture pass.

## Claude baseline (Opus 5.5 high, no skill, blind run)

Input: concept + team QA prompt only (`baseline-brief.md`). Output: `claude_baseline/thunderpeak/` (blend, build script, renders, `audit.json`). Took 28 min: 11 render/fix rounds plus 4 script-error runs.

| Metric | GPT 6.3 | Tripo | Claude baseline |
|---|---|---|---|
| Objects | 1 | 44 | 5 (rock, clouds, sign, lanterns, grass: one object per part type, e.g. all 3 clouds in one) |
| Tris | 6,632 | 17,801 | 4,959 |
| Faces | 1,616 quad + 3,400 tri, 0 ngon | 17,515 tri + 143 quad | 772 quad + 1,319 tri + **348 ngon** (331 on the rock, left by booleans) |
| Boundary edges | 0 | 1,467 | 371, all on single-sided grass (intended) |
| Non-manifold edges / verts | 0 / 0 | 0 / 168 | 0 / 0 |
| UVs / materials | none / none | none / none | **UV on every mesh, 11 materials** |
| Shading | smooth + sharp edges + custom normals | smooth by angle | flat only |

Visual read of the gray renders (front, 3/4) against the concept, my judgment and not yet the team's:
- **Proportion:** GPT's main peak dominates the silhouette, as in the concept. Claude's peaks are short and the mass reads as a pile of upright rock pillars.
- **Lightning bolt:** GPT's bolt runs from the summit down to the tunnel, as in the concept. Claude's is a short zigzag on the peak only.
- **Tunnel:** GPT's tunnel has the slanted arch of the concept. Claude's is a square recess.
- **Where Claude is ahead:** UVs, materials and a partial split into parts. GPT and Tripo have neither UVs nor materials.

### Gaps to close with a skill or tool (candidates)
1. **Proportion/silhouette drift.** The team prompt says "analyse concept proportions" and "self-check until equal to the sample", but Claude had no measurement and judged by eye over 11 rounds. Candidate tool: a silhouette match score (concept mask vs front render mask, IoU) plus key ratios (peak height / width, tunnel position).
2. **Ngons from booleans.** Candidate rule plus gate: no ngons at delivery (triangulate or quad-fill after a boolean), checked by mesh_audit.
3. **Shading.** Candidate rule: smooth shading with sharp edges by angle, as GPT did, instead of flat.
4. **Part structure.** Candidate rule (shared with the GPT finding): one object per semantic component (each cloud, each lantern, sign, rock body), each with its own collection and pivot.

## Implication for distillation

Rule to add to the build prompt or skill: keep each component as its own named object in its own collection, under a root empty, with the pivot at the part's contact point; never join at the end. The team's 11-point QA prompt has no output-structure rule, which is why GPT's result fell short here.
