# mushroom — concept notes

Concept 1369x1149 px, foreground bbox x 42..1327, y 20..1096 (1285 x 1076 px), width:height = 1.194.
World scale: height 10 m, width 11.94 m; world x = 0 at concept x-fraction 0.5; ground z = 0, front -Y.

## 1. Components
- main cap (red, cream spots), main gills (cream radial ribs under the cap)
- trunk (cream wood, vertical grooves, flared root base) with a tunnel cut in it
- side mushroom left (cap, gills, stem), side mushroom right (cap, gills, stem)
- cap spots: 2 on main cap front (big, left), 1 on each side cap; extra on the main cap back
- sign: upper arched board (mushroom icon), lower board (hourglass + 4 dashes), frame bars, metal corner plates, mount beams
- 2 hanging lanterns (hook, roof, glowing body, base)
- 3 mini mushrooms at the base, 3 rocks, 4 leaf clumps

## 2. Proportion sheet (measured with PIL, scripts in scratch/)
- Overall W:H = 1.194.
- Main cap: apex z 10.0 (1.00 H) at x +0.70 (x-frac 0.55). Widest x -5.95..+5.97; left extreme at z 5.9 (0.59 H), right extreme at z 7.0 (0.70 H) -> rim tilted ~5 deg, left down.
  Top outline (x, z): (-5.6,6.74) (-4.85,7.29) (-3.0,8.37) (-1.9,9.14) (-0.8,9.77) (0.35,9.95) (1.84,9.8) (2.58,9.43) (3.3,8.98) (4.07,8.67) (4.81,8.45) (5.55,7.96) (5.92,7.33): right side is a broad shoulder, left side a long slope.
  Lowest rim on the left ~z 5.15. Gills visible from the front rim (z ~6.8) down to the trunk joint (z ~5.35).
- Trunk: centre x -0.15. Half-width: z 5.0 -> 1.8, z 4.2 -> 1.95, z 3.5 -> 2.2, z 2.8 -> 2.5, z 2.0 -> 3.0, z 1.2 -> 3.5, z 0.5 -> 3.95, z 0 -> 4.15.
- Left side mushroom: cap x -4.92..-2.27 (R 1.33), top z 4.89 (0.49 H), rim ~3.4-3.6, tilted left-down; stem runs down-right into the trunk at z ~2.5.
- Right side mushroom: cap x 1.44..5.40 (R 1.98), top z 6.15 (0.615 H), rim 4.14 (inner) .. 3.85 (outer), tilted right-down; stem r ~0.48 down-left into trunk at z ~2.5.
- Tunnel: outer arch x -1.85..1.50 (0.28 W), top z 2.61 (0.26 H); inner dark x -1.15..0.80, top z 2.1; stepped concentric rings; floor threshold at the base.
- Sign: upper board x -1.43..1.07, z 3.63..4.63 (arched top); lower board x -1.62..1.21, z 2.64..3.65 -> sign bottom sits on the tunnel top.
- Lanterns: x -1.22 and 0.84, body z 1.7..2.35 (0.47 m wide), hung from the lower board.
- Spots: main big (centre -> x 1.07, z 8.9, 3.25 m wide x 2.15 tall in view); main left (x -3.35, z 7.77, 1.6 x 1.4); right side cap (x 4.25, z 5.5, ~1.0); left side cap (x -3.94, z 4.7, ~0.85).
- Mini mushrooms: left x -2.73 (cap r 0.47, top z 1.05), tiny left x -3.27 (r 0.3, top 0.6), right x 2.73 (r 0.36, top 0.85).
- Rocks: x -3.9 (h 0.85), x -2.3 (h 0.5), x 2.09 (h 0.65). Leaf clumps: left on trunk z 1.26..2.5, left ground, right on trunk z 1.25..2.58, right ground.

## 3. Hierarchy
- Primary: main cap, trunk.
- Secondary: gills, two side mushrooms (cap + stem), tunnel opening, root flare.
- Tertiary: spots, sign + icons, lanterns, mini mushrooms, rocks, leaves, trunk grooves.

## 4. Signature features
1. Huge red cap with big cream raised spots (big spot top-centre-right, smaller one left).
2. Fan of thick cream gills under the main cap, converging into the trunk.
3. Two smaller red side mushrooms sprouting from the trunk (left low, right high), each with gills and a spot.
4. Arched stepped tunnel at the base with the two-board sign above and two lanterns.

## 5. Surface style
- Caps (main, side, mini): round low-poly — round outline, visible medium planes, no hard creases. 20/16/14 radial segs, sharp at ~20 deg.
- Gills: smooth rounded ribs. Trunk and stems: smooth with grooves (no planes show). Spots: smooth raised pads.
- Sign boards, frame, lanterns: hard faceted (cut wood / metal), sharp at 35 deg.
- Rocks: round low-poly pebbles. Leaves: smooth.
