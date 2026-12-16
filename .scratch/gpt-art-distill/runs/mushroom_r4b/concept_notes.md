# Mushroom house: concept notes

Concept `concepts/mushroom.png`, 1369 x 1149 px. Foreground bbox x 42-1327, y 20-1096 (w 1285, h 1076).
Scale: total height 10 m, so 1 px = 0.0093 m. World X = 0 at concept x = 685; z = 0 at y = 1096. Front faces -Y.

## 1. Components
| Component | Objects |
|---|---|
| Main cap (red dome) | `mushroom_cap_01` |
| Gills under each cap | `mushroom_gills_01..03` |
| Trunk with tunnel opening | `mushroom_trunk_01` |
| Side mushroom caps (left small, right medium) | `mushroom_cap_02`, `mushroom_cap_03` |
| Side mushroom stems (grow out of the trunk) | `mushroom_stem_01`, `mushroom_stem_02` |
| Cream spots (raised pads) | `mushroom_spot_NN` |
| Sign: upper arched board, lower board, wood frame, icons | `mushroom_signboard_01/02`, `mushroom_signframe_01`, `mushroom_signicon_01` |
| Lanterns (2) | `mushroom_lantern_01/02` |
| Small ground mushrooms (3) | `mushroom_minishroom_01..03` |
| Rocks | `mushroom_rock_NN` |
| Leaf bushes | `mushroom_bush_NN` |

## 2. Proportion sheet (pixels -> fractions of W / H)
- Overall width : height = 1.194.
- Main cap: full width (x 0.00-1.00). Apex at h = 1.00, x = 0.555 (right of centre). Widest point of the rim: left at h 0.59, right at h 0.70, so the cap rolls about 5 deg down to the left. Rim underside lowest: left h 0.51, right h 0.64. Rim band about 0.05 H thick.
- Cap dome widths: h 0.93 -> 0.40 W; h 0.85 -> 0.63 W; h 0.78 -> 0.82 W; h 0.70 -> 0.95 W.
- Trunk: flared cone. Half-width: base (h 0) 0.35 W; h 0.10 0.33 W; h 0.20 0.28 W; h 0.31 0.22 W; h 0.40 0.18 W; h 0.50 0.16 W; trumpet flare into the gills at h 0.52-0.55. Centre x 0.49-0.50.
- Left small mushroom: cap x 0.086-0.31, top h 0.49, rim underside h 0.345. Stem runs down-right into the trunk at h 0.25-0.33.
- Right medium mushroom: cap x 0.62-0.95, top h 0.605 (just under the main rim), widest at h 0.46, rim underside h 0.387. Thick stem down-left into the trunk at h 0.25.
- Tunnel: outer frame x 0.34-0.62, top h 0.265; inner dark opening x 0.39-0.585, top h 0.225; floor at h 0. Round arch, near-vertical jambs to h 0.15. Two concentric stepped rings, then a deep dark tunnel.
- Sign: upper arched board x 0.38-0.585, h 0.36-0.46 (arched top); lower board x 0.365-0.60, h 0.265-0.365, frame rails top and bottom, dark corner plates. Icons: cream mushroom on the upper board; yellow hourglass + 4 dashes on the lower board.
- Lanterns: x 0.40 and 0.57, hanging from the sign bottom, h 0.17-0.26.
- Spots: main cap big spot x 0.455-0.726, centre h 0.89; main cap left spot x 0.15-0.29, centre h 0.76; right cap spot x 0.815-0.90, h 0.545; left cap spot x 0.14-0.205, h 0.455.
- Ground mushrooms: x 0.23-0.31 (cap top h 0.106), x 0.20-0.25 (h 0.066), x 0.70-0.755 (h 0.083).
- Rocks: x 0.145-0.20 (top h 0.09), x 0.29-0.33 (h 0.05), x 0.645-0.715 (h 0.065).
- Bushes: left flank x 0.10-0.26, h 0-0.25; right upper x 0.765-0.86, h 0.13-0.26; right lower x 0.64-0.815, h 0-0.13.

## 3. Hierarchy
- Primary: main cap, trunk.
- Secondary: gills, two side mushrooms (cap + stem), tunnel opening, sign.
- Tertiary: spots, lanterns, sign icons, ground mushrooms, rocks, leaf bushes.

## 4. Signature features
1. Huge red cap with big cream spots, wider than everything, rolling down to the left, with cream gill ribs fanning underneath.
2. Flared trunk with a round-arched tunnel and stepped concentric frame at the base, dark inside.
3. Two side mushrooms growing out of the trunk: small one left-low, bigger one right-high tucked under the main rim.
4. Two-tier wooden sign above the tunnel with two hanging glowing lanterns.

## 5. Surface style
| Component | Style | Why |
|---|---|---|
| Main cap, side caps | Round low-poly | Soft round outline, medium flat planes visible across the red, no hard creases. 18 / 16 radial segments, sharp by angle 20 deg. |
| Gills | Round low-poly | Soft ribs with visible planes between them. |
| Spots | Smooth | Soft cream gradients, raised rounded pads. |
| Trunk, stems | Smooth | Gradient shading, carved flowing grooves, no planes. 32 / 10 segments, no sharp edges. |
| Sign boards, frame, lanterns | Hard faceted | Cut wood and metal, flat planes and crisp edges. Sharp 35 deg. |
| Rocks | Round low-poly | Pale rounded boulders with a few planes. |
| Ground mushrooms | Smooth | Small soft forms. |
| Leaves | Smooth (closed thin leaves) | Rounded leaf clumps. |
