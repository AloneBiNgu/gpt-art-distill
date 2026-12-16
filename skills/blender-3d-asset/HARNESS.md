# Harness for blender-3d-asset (orchestrator only; the builder never reads this)

Two builds of the same skill on the same concept differ by about 0.05-0.15 in judged quality, which is more than any rule change made. So the orchestrator runs every asset twice and ships the better build.

1. Spawn two independent, blind builders, each following `SKILL.md`, each with its own output directory.
2. In each directory, run `tools/mesh_audit.py`.
   - **Over the tris budget only:** the builder's loop usually ends on its request budget, before its final audit. Run `blender -b <dir>/<asset>.blend --python tools/fit_budget.py -- <prefix> <budget> <new_dir>/<asset>.blend`, re-audit the copy, and use it in place of the build. The tool decimates only the heaviest mesh and refuses cuts over 50%.
   - **Any other failed gate** (section 4 of SKILL.md, or fewer separate parts than section 5 asks for): the build is out. If both builds are out, rebuild.

   Then run `tools/render_views.py` (640 px) on each build that remains.
3. If both pass, run `python tools/pick_build.py <concept.png> <dir_a> <dir_b> <prefix>`.
   - It asks a tool-less reviewer to compare the builds, once in each order.
   - When the two orders disagree, it rates each build alone, 3 times each.
   - Ship `pick`. Only when the ratings are equal too (`tie`), ship the build with the higher `iou` from `tools/silhouette.py`.

Cost: about 2 h of builder time per asset. Run the two builders in parallel.
