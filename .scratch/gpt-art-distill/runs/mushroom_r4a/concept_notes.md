# Mushroom house: concept notes

Concept: `concepts/mushroom.png`, 1369 x 1149 px. Foreground bbox x 42..1327, y 20..1096 (1285 x 1076 px).
Scale: total height 6.0 m, so 1 px = 0.00558 m; x = 0 at bbox centre (px 684.5), z = 0 at px row 1096.

## 1. Components
| Component | Object(s) |
|---|---|
| Main cap (red, domed, tilted, peak right of centre) | `mushroom_cap_01` |
| Main gills (radial cream fins under the cap) | `mushroom_gills_01` |
| Trunk (flared, root-ribbed, tunnel cut in front) | `mushroom_trunk_01` |
| Side mushroom left: cap, gills, stem | `mushroom_cap_02`, `mushroom_gills_02`, `mushroom_stem_01` |
| Side mushroom right: cap, gills, stem | `mushroom_cap_03`, `mushroom_gills_03`, `mushroom_stem_02` |
| Cream spots (2 front of main cap, 3 on its back, 1 per side cap) | `mushroom_spot_NN` |
| Sign: upper arched board with mushroom icon, lower board with hourglass + dashes, light-wood frames, bolts | `mushroom_signboard_01/02`, `mushroom_signframe_01/02`, `mushroom_signicon_01/02` |
| Lanterns hanging under the sign, either side of the tunnel | `mushroom_lantern_01/02` |
| Rocks at the base | `mushroom_rock_01..03` |
| Leaf bushes (2 on the trunk sides, 2 at the base) | `mushroom_bush_01..04` |
| Small ground mushrooms (2 left, 1 right) | `mushroom_sprout_01..03` |
| Back of the trunk (not painted): round window recess + frame, 1 bush, 1 rock, 3 cap spots so the back does not read blank | `mushroom_window_01`, `mushroom_bush_05`, `mushroom_rock_04`, `mushroom_spot_03..05` |

## 2. Proportion sheet (px -> m)
- Overall width : height = 1285 : 1076 = **1.19 : 1** (7.17 m x 6.0 m).
- Main cap: apex at px (755, 20) -> x +0.39, z 6.0 (peak 0.555 of width from the left, 1.0 of height). Widest 0.967 W at z 0.665 H. Rim bottom left z ~3.0 (y 560), right z ~3.65 (y 440): cap tilts ~5 deg, left side down. Rim lip is thick and rolled.
- Cap top width by height: 0.96 H -> 0.29 W, 0.93 -> 0.40, 0.89 -> 0.49, 0.85 -> 0.63, 0.81 -> 0.75, 0.78 -> 0.82, 0.74 -> 0.90, 0.70 -> 0.95.
- Trunk (centre x -0.04 m), half-width: z 0.06 -> 2.58, 0.54 -> 2.53, 1.2 -> 2.2 (incl. bushes), 1.54 -> 1.9, 2.21 -> 1.30, 2.49 -> 1.17, 2.77 -> 1.19, ~3.1 -> 1.1, then flares into the gills.
- Gills meet the trunk at about z 3.3-3.5 in front view.
- Big spot: centre (800, 140) -> x +0.64, z 5.33, 350 x 220 px = 0.27 W x 0.20 H. Small left spot: centre (322, 280) -> x -2.02, z 4.55, 175 x 150 px (0.14 W).
- Left side mushroom: cap x 152..440 (-2.97..-1.37), top z 2.93 (0.49 H), rim z 2.04; stem joins trunk at ~(-1.7, 1.5). Spot at (-2.37, 2.77).
- Right side mushroom: cap x 838..1265 (0.86..3.24), top z 3.62 (0.60 H), rim z 2.26; stem joins trunk at ~(1.5, 1.5). Spot at (2.56, 3.27).
- Tunnel: outer flared frame x 485..845 (0.28 W, 2.0 m), top z 1.57 (0.26 H); inner dark arch x 575..745 (0.95 m), top z 1.31. Centre x -0.11. Round arch, three receding frame rings.
- Sign: upper board x 530..795 (-0.86..0.62), z 2.17..2.78; lower board x 510..815 (-0.97..0.73), z 1.58..2.19. Centre x -0.12.
- Lanterns: hang from the lower board at x -0.73 and +0.50, z 1.58 down to ~1.02.
- Bushes: left upper x 178..305, z 0.76..1.48; right upper x 1025..1145, z 0.76..1.54; left base x 255..375; right base x 860..1095, z 0..0.79.
- Rocks: left x -2.33 (0.4 x 0.56 m), small left x -1.39 (0.3 m), right x 1.29 (0.5 x 0.37 m).
- Ground mushrooms: left big x -1.65 h 0.65 cap 0.57; left small x -1.97 h 0.38 cap 0.36; right x 1.64 h 0.51 cap 0.40.

## 3. Hierarchy
- Primary: main cap, trunk.
- Secondary: gills, two side mushrooms, tunnel opening.
- Tertiary: spots, sign, lanterns, bushes, rocks, ground mushrooms.

## 4. Signature features
1. Huge red cap, low-poly round, tilted, with two big raised cream spots (the big one on the upper right of the dome).
2. Thick radial cream gills under every cap.
3. Round-arched tunnel with a flared, receding frame and a dark recess, two lanterns either side.
4. Two-tier wooden sign above the tunnel (mushroom emblem, hourglass + dashes).
5. Two smaller mushrooms growing out of the trunk sides at different heights (right one bigger and higher).

## 5. Surface style per component
| Component | Style | Why |
|---|---|---|
| Main cap, side caps, ground-mushroom caps | Round low-poly | Round outline, medium flat planes visible across the dome and rim, no hard creases |
| Spots | Smooth | Soft rounded pads, gradient shading |
| Gills | Smooth | Soft gradient fins, separated by dark gaps |
| Trunk, side stems, ground-mushroom stems | Smooth | Gradient shading, flowing grooves, no planes |
| Sign boards, frames | Hard faceted | Cut wood planks, square edges |
| Lanterns | Hard faceted | Metal and glass |
| Rocks | Round low-poly | Rounded pebbles with soft visible planes |
| Leaves | Smooth (single-sided cards) | Soft leaves |
