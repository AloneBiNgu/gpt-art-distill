"""Fresh-eyes art review: concept + 5 gray renders -> the 5 most important fixes (no scores).

Usage: python tools/critic.py <concept.png> <render_dir> <prefix>
Needs <render_dir>/<prefix>_{front,side,back,34,34_wire}.png from tools/render_views.py.
Runs one tool-less `omp -p` session in the temp dir, so the reviewer sees only the images and this prompt,
never the build script or the builder's reasoning.
"""
import os
import subprocess
import sys
import tempfile

MODEL = "anthropic/claude-opus-5-5"
VIEWS = ("front", "side", "back", "34", "34_wire")
RULES = """1. Proportions and masses match the concept.
2. Silhouette, volume and curvature come first.
3. Intentional, natural asymmetry.
4. Soft, logical transitions between masses.
5. No visible primitive assembly.
6. Clear Primary / Secondary / Tertiary detail hierarchy.
7. Every edge and loop shapes the form.
8. Clean topology, edge flow follows curvature, no excess mesh.
9. Reads well in plain gray material.
10. Reads well from every view.
11. Tris spent where the model needs them."""

PROMPT = f"""You are a senior 3D art lead reviewing a game asset before it ships.
Image 1 is the concept. Images 2-6 are the model in plain gray clay: front, side, back, 3/4 and 3/4 wireframe.
The team's rules:
{RULES}
List the 5 most important problems, most important first: where the model differs from the concept, or breaks a rule.
For each, give: what is wrong, where (which view and which part), and one concrete modelling fix (shape, size, position, segment count, shading).
Judge only what the images show. No scores, no praise, no summary."""


def concept_path(concept):
    """Absolute path of the concept image; exits if it is missing."""
    concept = os.path.abspath(concept)
    if not os.path.isfile(concept):
        sys.exit(f"missing concept {concept}")
    return concept


def renders(render_dir, prefix):
    """The 5 review renders of one build, in VIEWS order; exits if one is missing."""
    out = []
    for v in VIEWS:
        p = os.path.abspath(os.path.join(render_dir, f"{prefix}_{v}.png"))
        if not os.path.isfile(p):
            sys.exit(f"missing render {p}; run tools/render_views.py first")
        out.append(p)
    return out


def ask(images, prompt):
    """One tool-less reviewer call in the temp dir: it sees only these images and this prompt."""
    tmp = tempfile.gettempdir()
    proc = subprocess.run(
        ["omp", "-p", "--model", MODEL, "--no-session", "--no-tools", "--no-lsp", "--cwd", tmp,
         *(f"@{p}" for p in images), prompt],
        cwd=tmp, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
    )
    if proc.returncode != 0:
        sys.exit(f"reviewer call failed ({proc.returncode}): {(proc.stdout + proc.stderr)[-500:]}")
    return proc.stdout


def main():
    concept, render_dir, prefix = sys.argv[1:4]
    print(ask([concept_path(concept), *renders(render_dir, prefix)], PROMPT).strip())


if __name__ == "__main__":
    main()
