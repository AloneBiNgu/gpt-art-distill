# Mushroom house: concept notes

Concept 1369x1149 px; asset bbox x 42..1327, y 20..1103 → W 1286 px, H 1084 px, **W:H = 1.186**.
Scale: H = 8.0 m → 1 px = 0.00738 m. World x = (px − 685)·s, z = (1100 − py)·s. Front faces −Y.

## 1. Components (one object each)
| Component | Object(s) |
|---|---|
| Main trunk (stem house body, flared base, vertical grooves, tunnel cut) | `mushroom_trunk_01` |
| Main cap (red) | `mushroom_cap_01` |
| Main gills (radial fins under main cap) | `mushroom_gills_01` |
| Main cap spots (2 front, 3 back/top) | `mushroom_spot_01..05` |
| Right side mushroom: stem, cap, gills, spot | `mushroom_stem_02`, `mushroom_cap_02`, `mushroom_gills_02`, `mushroom_spot_06` |
| Left side mushroom: stem, cap, gills, spot | `mushroom_stem_03`, `mushroom_cap_03`, `mushroom_gills_03`, `mushroom_spot_07` |
| Tunnel: 2 rolled arch rings (frame) | `mushroom_tunnelring_01..02` |
| Sign: upper arched board (mushroom icon), lower board (hourglass + dashes, rails, metal plates) | `mushroom_sign_01..02` |
| Lanterns ×2 (with bracket arm) | `mushroom_lantern_01..02` |
| Leaf clumps ×4 | `mushroom_bush_01..04` |
| Rocks ×3 + pebbles | `mushroom_rock_01..04` |
| Tiny ground mushrooms ×3 | `mushroom_minishroom_01..03` |

## 2. Proportion sheet (measured with PIL, `scratch/measure*.py`)
- Overall W:H 1.186; main cap spans the full width (−4.72..4.72 m).
- Main cap top: 1.00 H at x-fraction 0.55 (apex right of centre, x ≈ +0.47 m). Top profile (fraction of H): x0.10→0.74, 0.25→0.84, 0.40→0.96, 0.55→1.00, 0.70→0.96, 0.85→0.87, 0.95→0.82.
- Main cap rim: left end z ≈ 4.65 (lip bottom 4.13), right end z ≈ 5.6 (lip bottom 5.0) → rim rolls ~6° left-down; front rim sits higher than the sides (we see the gills from the front).
- Gills visible from front rim (z ≈ 5.5) down to trunk top (z ≈ 4.3); ~32-36 fins round.
- Trunk half-width (m): z0 3.45, z0.9 3.28, z1.35 3.02, z1.8 2.75, z2.2 2.45, z2.7 2.15, z3.3 1.85, z4.3 1.45. Centre x ≈ −0.1.
- Right side mushroom: cap x 1.14..4.28 (r 1.57, centre 2.71), top z 4.82 (0.60 H), rim ≈ 3.55, lip bottom 3.21; stem 0.75 m wide under cap, joins trunk at z ≈ 2.0. Spot centre (3.37, 4.35), 0.78×0.59 m.
- Left side mushroom: cap x −3.93..−1.81 (r 1.06, centre −2.87), top z 3.91 (0.49 H), rim ≈ 3.0, lip bottom 2.69; stem joins trunk z ≈ 1.8. Spot centre (−3.14, 3.68), 0.6×0.4 m.
- Main cap spots: big centre (0.86, 7.08), 2.56×1.6 m projected; left centre (−2.68, 6.05), 1.26×1.14 m.
- Tunnel: outer frame x −1.48..1.22 (centre −0.13, 0.28 W), top z 2.14 (0.27 H); middle ring top 1.92; dark opening 1.59 m wide, top 1.62.
- Sign: lower board x −1.29..0.96, z 2.14..2.95; upper arched board x −1.14..0.81, z 2.92..3.71 (sides 3.45). Both centred x ≈ −0.17.
- Lanterns: x −0.96 and 0.66, body z 1.43..1.9, hanging from lower board bottom.
- Leaf clumps: L-up x −3.74..−2.77 z 1.05..2.0; L-low x −3.17..−2.25 z 0..1.2; R-up x 2.51..3.4 z 1.05..2.07; R-low x 1.29..2.99 z 0..1.1.
- Tiny mushrooms: A (−2.18, cap z 0.48..0.87, r 0.37), B (−2.6, cap 0.3..0.53, r 0.24), C (2.14, cap 0.41..0.69, r 0.26).
- Rocks: (−1.88, h 0.44, w 0.52), (−3.13, h 0.6, w 0.45), (1.65, h 0.59, w 0.6), pebbles near 2.0.

## 3. Hierarchy
- Primary: main cap; trunk.
- Secondary: gills; two side mushrooms (stem+cap+gills); tunnel arch with frame rings; main cap spots.
- Tertiary: sign boards and icons, lanterns, leaf clumps, rocks, tiny mushrooms, small cap spots.

## 4. Signature features
1. Huge wide red cap, tilted (left lower), thick rolled rim, with the big cream spot top-right of centre and a smaller one on the left.
2. Deep radial gill fins under the main cap, visible from the front.
3. Two side mushrooms growing out of the trunk flanks: right one larger and higher, left one smaller and lower.
4. Arched tunnel entrance at the trunk base with concentric rolled frame rings, the two-board wooden sign above it, and two hanging lanterns.

## 5. Surface style per component
| Component | Style | Why |
|---|---|---|
| Caps (main, side, tiny) | **Round low-poly** | Round soft outline, medium flat planes visible across the red, no hard creases |
| Gills | Round low-poly | Rounded fins, crisp grooves between them |
| Spots | Smooth | Cream pads shaded in gradients, no planes |
| Trunk, side stems | Smooth | Gradient shading with long vertical groove lines |
| Tunnel rings | Smooth | Rolled, gradient-shaded lips |
| Sign boards, posts, plates | Hard faceted | Cut wood and metal |
| Lanterns | Hard faceted | Metal frame |
| Leaves | Round low-poly | Soft leaves with visible planes |
| Rocks | Round low-poly | Soft rounded stones with planes |
