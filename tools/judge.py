"""Vision judge J: concept image + 5 gray renders, fixed atomic questions (never tune them during the loop).

Use in an omp eval Python cell:
    %load tools/judge.py
    await judge_run(run_dir)            # judge of record: Opus via `omp -p` (see .scratch/gpt-art-distill/calibration.md)
    await cheap_judge_run(run_dir)      # eval `judge()` helper; kept for reference only
Both take concept= (default run.json "concept") and runs= (default 3, averaged), and write
<run_dir>/judge.json {judge, J, spread, J_rules, runs: [{J, J_rules, raw}]}.
"""
import asyncio
import glob
import json
import os
import re
import tempfile

VIEWS = ("front", "side", "back", "34", "34_wire")
LEVELS = [
    "not at all",
    "slightly",
    "partly",
    "mostly",
    "fully",
]

# id -> (weight, question). One per team QA rule (team-qa-prompt.md, in order), plus concept fidelity at 3x.
RULES = {
    "proportion": (1, "The sizes and height/width ratios of the model's main masses match those of the concept image."),
    "silhouette_volume": (1, "The model's outline reads clearly and its masses have full volume and curved surfaces, not flat slabs."),
    "asymmetry": (1, "The model is not mirror-symmetric; its asymmetry looks natural and deliberate, like the concept."),
    "transitions": (1, "Where masses meet they blend into each other with soft transitions; no piece floats or just pokes through another."),
    "not_primitive": (1, "No part looks like an unmodified basic primitive (plain cube, cylinder, sphere, cone)."),
    "detail_hierarchy": (1, "The model shows large primary forms, medium secondary forms and small tertiary details, each clearly smaller than the last."),
    "purposeful_edges": (1, "In the wireframe view, edges are concentrated where the surface changes shape, and flat areas use few edges."),
    "clean_topology": (1, "In the wireframe view, the mesh is clean: edge loops follow the curves, with no dense clusters, slivers or tangled faces."),
    "gray_appeal": (1, "In plain gray material with no texture, the model already looks like an appealing finished game asset."),
    "all_views": (1, "The model looks finished from every view: front, side, back and 3/4, with no empty, hollow or unmodelled side."),
    "tris_optimized": (1, "The wireframe density suits a single hero building prop in a mobile/stylized game: no wasted dense areas, no visibly faceted curves."),
    "concept_fidelity": (3, "The model reproduces the concept image: the same components (count and kind), the same shapes for each, placed in the same arrangement."),
}


# Images only: the tris count is already the G gate `tris_budget`, so it stays out of J.
STATE = (
    "Image 1 is the concept art for a 3D game asset. Images 2-6 are gray clay renders of a 3D model built from it: "
    "front, side, back, 3/4, and 3/4 wireframe. Judge the model in images 2-6 against image 1."
)


def _inputs(run_dir, concept):
    run = json.load(open(os.path.join(run_dir, "run.json"), encoding="utf-8"))
    concept = concept or run["concept"]
    renders = []
    for v in VIEWS:
        hits = glob.glob(os.path.join(run_dir, f"{glob.escape(run['prefix'])}*_{v}.png"))
        assert len(hits) == 1, f"need one render for view {v!r} in {run_dir}, got {hits}"
        renders.append(hits[0])
    return [os.path.abspath(concept), *map(os.path.abspath, renders)], STATE


def _run_entry(levels, raw):
    """levels: {id: level index 0..len(LEVELS)-1, may be fractional}."""
    rules = {k: levels[k] / (len(LEVELS) - 1) for k in RULES}
    total_w = sum(w for w, _ in RULES.values())
    return {"J": sum(RULES[k][0] * s for k, s in rules.items()) / total_w, "J_rules": rules, "raw": raw}


def _write(run_dir, name, out_runs):
    js = [r["J"] for r in out_runs]
    out = {
        "judge": name,
        "J": sum(js) / len(js),
        "spread": max(js) - min(js),
        "J_rules": {k: sum(r["J_rules"][k] for r in out_runs) / len(out_runs) for k in RULES},
        "runs": out_runs,
    }
    json.dump(out, open(os.path.join(run_dir, "judge.json"), "w", encoding="utf-8"), indent=1, default=str)
    return out


async def cheap_judge_run(run_dir, concept=None, runs=3):
    images, state = _inputs(run_dir, concept)
    questions = {k: {"type": "score", "instructions": q, "criteria": LEVELS} for k, (_, q) in RULES.items()}
    out_runs = []
    for _ in range(runs):
        raw = await judge(state, questions, images=images)
        out_runs.append(_run_entry({k: raw[k]["score"] for k in RULES}, raw))
    return _write(run_dir, "eval judge()", out_runs)


OPUS_MODEL = "anthropic/claude-opus-5-5"  # pinned: a fuzzy "opus" could drift mid-loop


def _opus_prompt(state):
    scale = ", ".join(f"{i} = {t}" for i, t in enumerate(LEVELS))
    qs = "\n".join(f'- "{k}": {q}' for k, (_, q) in RULES.items())
    return (
        f"{state}\nFor each statement below, rate how true it is of the model on this scale: {scale}. "
        "Rate each statement on its own, from what the images show.\n"
        f"{qs}\nReply with exactly one JSON object mapping each id to an integer 0-{len(LEVELS) - 1}, and no other text."
    )


async def judge_run(run_dir, concept=None, runs=3):
    """Opus judge in a fresh, tool-less omp print session (no repo context), one session per run, sequential."""
    images, state = _inputs(run_dir, concept)
    tmp = tempfile.gettempdir()
    out_runs = []
    for _ in range(runs):
        proc = await asyncio.create_subprocess_exec(
            "omp", "-p", "--model", OPUS_MODEL, "--no-session", "--no-tools", "--no-lsp", "--cwd", tmp,
            *(f"@{p}" for p in images), _opus_prompt(state),
            cwd=tmp, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
        )
        text = (await proc.communicate())[0].decode("utf-8", "replace")
        m = re.findall(r"\{[^{}]*\}", text)
        assert proc.returncode == 0 and m, f"omp judge failed ({proc.returncode}): {text[-500:]}"
        raw = json.loads(m[-1])
        levels = {k: int(raw[k]) for k in RULES}
        assert all(0 <= v < len(LEVELS) for v in levels.values()), raw
        out_runs.append(_run_entry(levels, raw))
    return _write(run_dir, f"omp -p --model {OPUS_MODEL}", out_runs)
