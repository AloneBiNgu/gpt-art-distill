"""Best-of-2 selector: which of two builds of the same concept should ship (no scores).

Usage: python tools/pick_build.py <concept.png> <dir_a> <dir_b> <prefix>
Needs <dir>/<prefix>_{front,side,back,34,34_wire}.png in both dirs (tools/render_views.py).
Asks a tool-less reviewer twice, once per order, to cancel position bias.
When the two orders disagree (the pairwise ask has a position bias), each build is rated alone, 1-10,
RATE_RUNS times, and the higher mean wins; "tie" only if the means are equal.
Prints JSON {"pick": "a"|"b"|"tie", "votes": [...], "ratings": {...}}.
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor

from critic import RULES, ask, concept_path, renders

RATE_RUNS = 3

PROMPT = f"""You are a senior 3D art lead choosing which of two builds of the same game asset ships.
Image 1 is the concept. Images 2-6 are build X in plain gray clay: front, side, back, 3/4 and 3/4 wireframe.
Images 7-11 are build Y, same views.
The team's rules:
{RULES}
Pick the build that matches the concept better and breaks fewer rules, the one an art lead would accept.
Answer with one line: PICK: X or PICK: Y, then at most 3 short reasons."""

RATE_PROMPT = f"""You are a senior 3D art lead reviewing a game asset before it ships.
Image 1 is the concept. Images 2-6 are the model in plain gray clay: front, side, back, 3/4 and 3/4 wireframe.
The team's rules:
{RULES}
Rate how ready this model is to ship against the concept and the rules, from 1 (unusable) to 10 (ship as is).
Answer with one line: RATING: <integer>, then at most 3 short reasons."""


def _ask(concept, x, y):
    out = ask([concept, *x, *y], PROMPT)
    text = out.upper()
    has_x, has_y = "PICK: X" in text, "PICK: Y" in text
    if has_x == has_y:
        sys.exit(f"selector gave no single pick: {out[-300:]}")
    return "X" if has_x else "Y"


def _rate(concept, imgs):
    out = ask([concept, *imgs], RATE_PROMPT)
    m = re.search(r"RATING:\s*(\d+)", out, re.IGNORECASE)
    if not m or not 1 <= int(m.group(1)) <= 10:
        sys.exit(f"selector gave no rating from 1 to 10: {out[-300:]}")
    return int(m.group(1))


def main():
    concept, dir_a, dir_b, prefix = sys.argv[1:5]
    concept = concept_path(concept)
    a, b = renders(dir_a, prefix), renders(dir_b, prefix)
    with ThreadPoolExecutor(2) as ex:
        f1, f2 = ex.submit(_ask, concept, a, b), ex.submit(_ask, concept, b, a)
        first = "a" if f1.result() == "X" else "b"   # a shown first
        second = "b" if f2.result() == "X" else "a"  # b shown first
    out = {"pick": first if first == second else "tie", "votes": [first, second]}
    if out["pick"] == "tie":
        with ThreadPoolExecutor(2 * RATE_RUNS) as ex:
            ra = [ex.submit(_rate, concept, a) for _ in range(RATE_RUNS)]
            rb = [ex.submit(_rate, concept, b) for _ in range(RATE_RUNS)]
            ratings = {"a": [f.result() for f in ra], "b": [f.result() for f in rb]}
        ma, mb = sum(ratings["a"]) / RATE_RUNS, sum(ratings["b"]) / RATE_RUNS
        out.update(pick="a" if ma > mb else "b" if mb > ma else "tie", ratings=ratings)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
