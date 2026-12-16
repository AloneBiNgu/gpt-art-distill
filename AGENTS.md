## Project

Design skills, harness and tools that tune an agent's behaviour without fine-tuning the LLM: all improvement comes from context (skills, rules, memory), tooling and orchestration; model weights are never changed.

Target agents: Claude (Opus, Fable) and GPT. Goal: distill how GPT 6.3 produces art output (3D models/meshes, VFX, SFX), where it currently beats Claude (cleaner meshes in particular), into skills, workflows, tools or harness that let Claude reach the same quality. Every claimed improvement is measured against a no-skill baseline on held-out tasks.

## Agent skills

### Issue tracker

Issues and specs live as local markdown files under `.scratch/<feature>/`. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-role vocabulary (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
