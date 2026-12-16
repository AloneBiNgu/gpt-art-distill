# Mushroom house: concept notes

Concept: `.scratch/gpt-art-distill/concepts/mushroom.png` (1369x1149). Foreground bbox x 42..1327, y 20..1096 → 1285 x 1076 px.
Fractions below: fx = (x-42)/1285 from the left, fy = (1096-y)/1076 from the ground.
Model scale: height H = 8.0 m, width W = 9.55 m (1 fx = 9.55 m, 1 fy = 8.0 m). Door centre (fx 0.485) at x = 0. Ground z = 0, front -Y.

## 1. Components
- Main cap (red, huge, tilted), main gills (cream fan under the cap), main stem (tan, root-flared trunk with the tunnel).
- Side mushroom right (medium): cap, gills, stem growing out of the trunk. Side mushroom left (small): cap, gills, stem.
- Cream spots: 2 on the main cap (big top-front, smaller left), 1 on the right cap, 1 on the left cap.
- Tunnel: arched opening with stepped rounded frame rings, dark interior.
- Sign: upper arched board (dark plank, light frame, cream mushroom icon), lower rectangular board (beam frame, metal corner plates, yellow hourglass + dash line).
- Two lanterns hanging under the lower board, either side of the door.
- Ground decor: 3 small toadstools (2 front-left, 1 front-right), rocks (left, front-left, right + pebbles), leaf bushes (left side, right side, front-left, front-right).

## 2. Proportion sheet (measured with scratch/measure.py)
- Overall width : height = 1.194 (9.55 x 8.0 m).
- Main cap: full width fx 0.0..1.0 (x -4.63..+4.92, centre x +0.14). Top fy 1.0 at fx 0.56 (x +0.72): apex right of centre.
  Left extreme at fy 0.60 (z 4.8), right extreme at fy 0.70 (z 5.6): cap tilted ~5° up to the right.
  Rim underside: left fy 0.52 (z 4.15), right fy 0.64 (z 5.1). Red rim band in the centre front at fy ~0.70.
- Gills: visible fy 0.535..0.71 in the centre (z 4.3..5.7); ~16 rounded ribs across the front half → ~26-32 in total.
- Main stem (half-width, measured from the outline): ground r ≈ 3.35 (fx 0.146..0.85), fy 0.2 r ≈ 2.8, fy 0.3 r ≈ 2.4, fy 0.4 r ≈ 1.9, fy 0.5 r ≈ 1.55, neck under gills fy 0.53 r ≈ 1.4.
- Right side mushroom: cap fx 0.621..0.952 (x 1.30..4.46, w 3.16), top fy 0.605 (z 4.84), rim bottom fy 0.377 (z 3.0). Stem fx 0.665..0.79, fy 0.41..0.256, leaning outward right.
- Left side mushroom: cap fx 0.086..0.31 (x -3.81..-1.67, w 2.14), top fy 0.51 (z 4.08), rim bottom fy 0.345 (z 2.76). Stem fx 0.18..0.28, fy 0.39..0.256, leaning outward left.
- Spots: main big fx 0.455..0.726, fy 0.79..0.99 (x 1.0 z 7.1, 3.3 x 1.75 m projected); main left fx 0.152..0.285, fy 0.69..0.83 (x -2.55 z 6.1, 1.6 x 1.2 m);
  right cap fx 0.815..0.899 (x 3.55 z 4.25, 1.0 x 0.6 m); left cap fx 0.137..0.203 (x -3.0 z 3.9, 0.63 x 0.4 m).
- Tunnel: outer frame fx 0.345..0.625 (w 2.67 m), top fy 0.266 (z 2.13); inner dark fx 0.403..0.567 (w 1.56 m), top fy 0.22 (z 1.76). Round arch, 3 stepped rings.
- Sign: upper board fx 0.38..0.59 (w 2.0 m), fy 0.36..0.46 (z 2.9..3.68), arched top. Lower board fx 0.364..0.606 (w 2.3 m), fy 0.264..0.366 (z 2.11..2.93), sits right on the arch top.
- Lanterns: x ±0.81 (fx 0.40 / 0.57), body fy 0.17..0.26 (z 1.36..2.1), hung from the lower board.
- Toadstools: front-left big fx 0.232..0.31, top fy 0.11 (z 0.86); front-left small fx 0.2..0.25, top fy 0.067 (z 0.53); front-right fx 0.70..0.76, top fy 0.085 (z 0.68).
- Rocks: left fx 0.146..0.2 (h 0.7 m); front-left fx 0.286..0.33 (h 0.45); right fx 0.64..0.71 (h 0.55).
- Bushes: left side fx 0.1..0.2, fy 0.125..0.25; right side fx 0.765..0.856, fy 0.125..0.26; front-left fx 0.165..0.26, fy 0..0.14; front-right fx 0.64..0.82, fy 0..0.13.

## 3. Hierarchy
- Primary: main cap, main stem (trunk with root flare).
- Secondary: main gills, the two side mushrooms (cap + gills + stem), tunnel opening and frame rings, sign boards.
- Tertiary: spots, lanterns, sign icons, toadstools, rocks, leaves.

## 4. Signature features
1. Huge red cap with big cream spots (big spot top-front right of the apex, smaller one left), tilted up to the right.
2. Cream gill fan hanging under the cap, reading from the front.
3. Arched tunnel door at the trunk base with stepped rounded rings and dark interior, lanterns either side.
4. Two-tier wooden sign above the door (mushroom icon, hourglass + dashes).
Also: the two smaller side mushrooms growing out of the trunk (right bigger and higher than left).

## 5. Surface style per component
- Caps (main, side, toadstools): **round low-poly** (soft round outline, visible medium planes, no hard creases). 16-20 radial segs, sharp at ~20°.
- Spots: **smooth** raised pads.
- Gills: **smooth** rounded ribs with deep grooves (sharp only in the grooves).
- Stems / trunk: **smooth** (flowing gradients, soft grooves), 24-28 radial segs.
- Door frame rings: smooth (same as trunk).
- Sign boards, beams, plates: **hard faceted** (cut wood/metal), sharp at 35°.
- Lanterns: hard faceted metal.
- Rocks: **round low-poly** pebbles.
- Leaves: round low-poly chunky leaves.
