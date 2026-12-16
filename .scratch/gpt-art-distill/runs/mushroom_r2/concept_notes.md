# Mushroom house: concept notes

Concept `concepts/mushroom.png`, 1369x1149 px, foreground bbox x 42-1327, y 20-1103 (1285 x 1083 px).
Scale: total height 8.0 m, so 1 px = 0.00739 m; width 9.49 m. World x = (px - 684.5) * s, z = (1103 - py) * s. Front faces -Y.

## 1. Components
| Component | Object(s) | Level |
|---|---|---|
| Main cap (red, faceted dome, wide brim) | `mushroom_cap_01` | primary |
| Trunk / stem with flared root lobes | `mushroom_trunk_01` | primary |
| Main gills (radial cream ribs funnelling into the trunk) | `mushroom_gills_01` | secondary |
| Left small mushroom (cap, gills, curved stem out of trunk) | `mushroom_cap_02`, `mushroom_gills_02`, `mushroom_stem_02` | secondary |
| Right medium mushroom | `mushroom_cap_03`, `mushroom_gills_03`, `mushroom_stem_03` | secondary |
| Tunnel: stepped flared frame, dark bore, light floor | `mushroom_tunnelframe_01`, `mushroom_tunnelfloor_01` (bore cut into trunk) | secondary |
| Cap spots (cream, raised, follow the cap) | `mushroom_spot_NN` | tertiary |
| Sign: arched upper board + lower board, frames, bolts | `mushroom_signboard_01/02`, `mushroom_signframe_01/02`, `mushroom_signbolt_NN` | tertiary |
| Sign icons: mushroom, hourglass, 4 dashes (glow) | `mushroom_signicon_01/02`, `mushroom_signdash_NN` | tertiary |
| Lanterns x2 hanging under the sign | `mushroom_lantern_01/02`, `mushroom_lanternglass_01/02` | tertiary |
| Base mini mushrooms x3 | `mushroom_minicap_NN`, `mushroom_ministem_NN` | tertiary |
| Rocks x3 + pebbles | `mushroom_rock_NN` | tertiary |
| Leaf bushes x4 (base left/right, mid-side left/right) | `mushroom_bush_NN` | tertiary |

## 2. Proportion sheet (fractions of bbox; x from left, z from bottom)
- Overall W:H = 1.187 (9.49 m x 8.0 m).
- Main cap: x 0.00-1.00; peak z 1.00 at x 0.55; top z 0.59 at x 0.0, 0.75 at x 1.0 (left brim droops lower, right brim flatter/higher). Rim bottom z ~0.53 (left) to ~0.63 (right). Dome height above rim ~0.40 H.
- Gills: visible band z 0.53-0.72, ribs converge into trunk top at z ~0.55.
- Trunk: base x 0.14-0.85 (6.7 m wide); at z 0.25 x 0.22-0.76; at z 0.37 x 0.27-0.68; under cap (z 0.55) x 0.33-0.63 (2.8 m). Flared root lobes at base; vertical wood grooves.
- Tunnel: outer frame x 0.34-0.63, top z 0.27 (2.73 m wide, 2.15 m tall); inner dark bore x 0.39-0.57, top z 0.21 (1.77 m wide, 1.72 m tall); round arch; light floor.
- Sign upper board (arched top): x 0.38-0.58, z 0.37-0.47. Lower board: x 0.36-0.60, z 0.27-0.37.
- Lanterns: x 0.40 and 0.57, z 0.17-0.25, hung from the lower board.
- Left small mushroom cap: x 0.09-0.31, z 0.34-0.49; stem enters trunk at x ~0.28, z ~0.26.
- Right mushroom cap: x 0.62-0.95, z 0.38-0.61; stem (0.75 m thick) enters trunk at x ~0.72, z ~0.26.
- Main cap spots: big top spot centre x 0.59, z 0.89, size 0.27 W x 0.20 H; left spot centre x 0.19, z 0.75, size 0.14 W x 0.14 H.
- Base minis: left big x 0.23-0.31 top z 0.11; left small x 0.20-0.25 top z 0.07; right x 0.70-0.76 top z 0.09.
- Rocks: left x 0.15-0.20 (h 0.10), x 0.29-0.33 (h 0.04); right x 0.64-0.69 (h 0.06).
- Bushes: left base x 0.16-0.26 z 0-0.15; left side x 0.10-0.21 z 0.13-0.25; right side x 0.77-0.86 z 0.13-0.26; right base x 0.64-0.82 z 0-0.14.

## 3. Hierarchy
- Primary: main cap, trunk.
- Secondary: gills, two side mushrooms, tunnel frame + bore.
- Tertiary: spots, sign, lanterns, minis, rocks, bushes.

## 4. Signature features
1. Huge red faceted cap with cream spots (big one on top-right of the dome, one on the left), wide brim drooping on the left.
2. Cream radial gills funnelling into a flared, root-lobed trunk.
3. Round-arched tunnel with stepped flared rings and a dark bore, flanked by two glowing lanterns.
4. Two-tier wooden sign (mushroom icon; hourglass + dashes) above the tunnel; two side mushrooms growing out of the trunk (left small and low, right larger and higher).

## 5. Style
Stylized low-poly: cap reads as large irregular planar facets (~12-16 around) with soft shading; trunk smooth with broad vertical grooves; chunky, rounded proportions; flat colours (red, cream, warm wood, dark brown, warm glow, sage leaves, gray rocks).
Hero building: 5,000-8,000 tris.
