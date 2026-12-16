# Mushroom house — concept notes

Concept 1369x1149 px, foreground bbox x 42-1327, y 20-1096 (W 1285, H 1076). Model: H = 8 m, W = 9.55 m,
X = (xfrac - 0.5) * 9.55, Z = hfrac * 8, ground z = 0, front -Y.

## 1. Components
- Primary: big red cap (+ underside gills), flared tan trunk.
- Secondary: left side mushroom (cap, gills, stem), right side mushroom (cap, gills, stem), tunnel opening + arch frame,
  two-board wooden sign.
- Tertiary: cream spots (2 front on big cap, more around back; 1 on each side cap), 2 hanging lanterns,
  sign icons (mushroom, hourglass, 4 dashes), 3 tiny mushrooms at the base, rocks/pebbles, 4 leaf clumps.

## 2. Proportion sheet (measured, measure.py)
- Overall W:H = 1.194.
- Big cap: full width xfrac 0-1. Peak at xfrac 0.55 (X +0.48, z 8.0). Top profile (X: z):
  -3.8: 5.93, -2.87: 6.5, -1.9: 7.1, -0.96: 7.7, 0: 7.96, 0.96: 7.96, 1.9: 7.65, 2.87: 7.07, 3.8: 6.78, 4.3: 6.55.
  Rim tip left z 4.6, right z 5.65 → cap tilts ~6° down to the left. Rim bottom left z 4.2, right z 5.0. Rim lip ~0.35 m thick, rolled.
  Front rim bottom at centre appears at z ~5.45: gills visible below it (concept camera slightly below the rim).
- Gills: radial rounded fins from the rim down to the trunk top, meeting the trunk at z ~4.3, r ~1.45. ~26-30 fins round.
- Trunk half-width: z 0: 3.39 | z 1.44: 2.96 | z 2.2: 2.53 | z 2.96: 1.96 | z 3.7: 1.58 | z 4.16: 1.48. Centre X ≈ -0.1. Concave flare, vertical flutes/roots at the base.
- Tunnel: outer arch frame X -1.53..1.24 (w 2.77, centre -0.14), top z 2.16. Inner dark opening X -0.93..0.64 (w 1.57), top z ~1.55. Round arch, stepped concentric rings, deep.
- Sign upper board: X -1.13..0.88, z 2.92-3.72, arched top, mushroom icon. Lower board: X -1.32..0.96, z 2.16-2.96, hourglass + 4 dashes, corner plates.
- Lanterns: X -0.96 and +0.67, hook z 2.1, body z 1.38-1.9, ~0.45 wide.
- Left side mushroom: cap X -3.97..-1.81 (w 2.16, centre -2.9), z 2.72-3.92; spot at X -3.15 z 3.69 (0.65 m). Stem leans down-right into the trunk at ~z 2.0.
- Right side mushroom: cap X 1.15..4.3 (w 3.15, centre 2.75), z 3.0-4.84; spot at X 3.42 z 4.36 (0.8 m). Stem leans down-left into the trunk at ~z 1.2-1.6.
- Big cap spots: big X +0.88 z 7.1 (2.6 x 1.6 m on screen), left X -2.7 z 6.08 (1.3 m).
- Tiny mushrooms: left big X -2.19 (w 0.75, top z 0.85), left small X -2.62 (w 0.48, top z 0.5), right X 2.18 (w 0.56, top z 0.65).
- Rocks: left X -3.56..-2.9 top z 0.7; mid-left X -2.1..-1.63 top z 0.38; right X 1.37..1.97 top z 0.53.
- Leaf clumps: left side X -3.8..-2.85 z 1.0-2.1; base-left X -3.2..-2.3 z 0-1.2; right side X 2.6..3.4 z 1.1-2.2; base-right X 1.4..3.0 z 0-1.2.

## 3. Hierarchy
- Primary: big cap, trunk.
- Secondary: gills, side mushrooms, tunnel + frame, sign boards.
- Tertiary: spots, lanterns, icons, tiny mushrooms, rocks, leaves.

## 4. Signature features
1. Huge red cap with big cream spots, tilted, peak right of centre, wide rolled rim.
2. Radial gill fins under the cap flowing into the trunk.
3. Round arched tunnel at the trunk base with stepped rings, flanked by two hanging lanterns, under the two-board sign.
4. Two smaller red mushrooms growing out of the trunk sides (left lower/smaller, right higher/bigger).

## 5. Surface style
- Big cap, side caps, tiny caps: round low-poly (visible medium planes, soft outline) → 18-20 segs, sharp by angle ~20°.
- Rocks: round low-poly.
- Trunk, stems, gills, spots, arch frame: smooth (gradients, flowing grooves) → 24-32 segs, no sharp edges.
- Sign wood, lanterns: hard faceted (cut wood, metal) → sharp 35°.
- Leaves: smooth closed leaves.
