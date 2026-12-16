# Baseline run brief (Claude, no skill)

Same input as GPT 6.3 got: one concept image and the team QA prompt. No distilled skill, no findings.
Reuse this file unchanged for every baseline run, so that later "Claude + skill" runs differ by the skill alone.

## Inputs
- Concept: `.scratch/gpt-art-distill/concepts/<asset>.png`
- Prompt: `.scratch/gpt-art-distill/team-qa-prompt.md` (follow every line)

## Task (sent to the agent as written)
Build a game-ready 3D model in Blender that matches the concept image, following every rule in the team QA prompt.
- Blender: `C:/Program Files/Blender Foundation/Blender 5.2/blender.exe`, run headless (`-b --factory-startup --python <script>`); delete the default scene objects.
- Write your build script(s) to `.scratch/gpt-art-distill/claude_baseline/<asset>/` and save the result as `<asset>.blend` there.
- Self-check renders: `blender -b <asset>.blend --python tools/render_views.py -- <name_prefix> <out_dir> 640` renders front, side, back, 3/4 and a 3/4 wireframe. Look at the PNGs and iterate until the model matches the concept.
- Scratch files only under `C:/Users/LAP14771/AppData/Local/Temp` or your output folder. Run one Blender job at a time.
- Blind run: do not open any other `.blend`, and do not read anything in `.scratch/gpt-art-distill/` except your inputs and your own output folder.
- Finish by listing the objects in the .blend and stating the number of render/fix iterations you ran.

## Scoring (run by the orchestrator, not the agent)
`tools/mesh_audit.py` metrics plus `tools/render_views.py` renders, compared with the GPT 6.3 and Tripo results in `findings-thunderpeak.md`, then a team art review.
