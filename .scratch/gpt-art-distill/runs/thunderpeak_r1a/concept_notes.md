# Thunderpeak — concept notes

Concept `concepts/thunderpeak.png`, 1536 x 1024 px, cream background (0.99, 0.93, 0.87).
Measured with `measure.py` (PIL, colour classes + foreground mask) and zoomed crops.

World mapping used by the build (1 unit = 1 m, 100 px = 1 m):
`X = (px - 780) / 100`, `Z = (905 - py) / 100`, front = -Y, ground z = 0 at py 905 (rock base line).

## 1. Components

| Component | Objects |
|---|---|
| main peak (right-centre, tallest) | `thunderpeak_peak_01` |
| left peak (behind, lower) | `thunderpeak_peak_02` |
| front ridge holding the tunnel | `thunderpeak_ridge_01` |
| rock blocks / terraces (left steps, right steps, front boulders, back) | `thunderpeak_rock_NN` |
| clouds (summit, left summit, small right) | `thunderpeak_cloud_01..03` |
| lightning bolt (emissive, summit to tunnel) | `thunderpeak_bolt_01` |
| tunnel glow jambs (left, right chevrons) | `thunderpeak_tunnelglow_01..02` |
| tunnel wooden frame | `thunderpeak_tunnelframe_01` |
| sign: top board, lower board, 2 posts, icons (mushroom, hourglass, dashes) | `thunderpeak_sign_*` |
| lanterns (2, hang under lower board) | `thunderpeak_lantern_01..02` |
| grass tufts (7 front, 2 back) | `thunderpeak_grass_NN` |

## 2. Proportion sheet (px on the concept)

- Rock base x 250..1310 (W = 1060 px = 10.6 m); top of model (main cloud) py 25, base py 905 (H = 880 px = 8.8 m). W:H = 1.20 (1.27 with the soft ground shadow, which the silhouette mask includes).
- Main peak summit: x 930 (0.64 of W from left), py 150 -> 0.86 H (Z 7.55), hidden in its cloud.
- Left peak summit: x 570 (0.30 W), py 275 -> 0.72 H (Z 6.3).
- Clouds: main x 685..1110, py 25..215 (Z 6.9..8.8); left x 405..685, py 195..315 (Z 5.9..7.1); small right x 968..1145, py 268..335 (Z 5.7..6.4).
- Left outline steps (X, Z): (-5.3, 1.9) (-4.95, 2.6) (-4.6, 3.3) (-4.3, 4.1) (-4.0, 4.45) then the left peak slope.
- Right outline steps: (5.3, 0.45) (4.97, 2.07) (4.65, 2.56) (4.33, 3.2) (4.0, 4.15) (3.7, 4.46) then the main peak slope.
- Tunnel opening: elongated hexagon, top py 652 (Z 2.53), widest at py 728 (x 615..888), base x 670..858. Width 0.26 W, height 0.29 H. Dark interior, wooden inner frame ~14 px.
- Glow jambs: chevrons "<" and ">" just outside the opening, ~38 px wide, from the ground up to the sign.
- Sign: top board x 660..870, py 485..570 (gabled top, mushroom icon centre x 760); lower board x 638..880, py 572..650 (hourglass at x 688, 4 dashes x 725..840). Centre of the sign X -0.2, Z 2.55..4.2. Wooden posts at the board ends.
- Lanterns: hang from the lower board at x 680 and 830, py 660..745 (Z 2.45..1.6), ~35 px wide.
- Bolt centreline: (935,140) -> (812,272) -> (958,262) -> (660,455) -> (775,452) -> (905,535) -> (893,650), width ~42 px; 3 zigzags; it starts in the summit cloud and meets the right jamb above the tunnel.
- Front boulders: bottom-left x 340..560 top py 775; small x 555..645 top py 845; right x 900..1060 top py 790 and x 1055..1265 top py 760.
- Grass tufts (px): (420,445) (635,385) (415,630) (515,885) (1045,545) (1160,725) (965,885).

## 3. Hierarchy

- Primary: main peak, left peak, front ridge (tunnel mass).
- Secondary: stepped rock blocks on left/right flanks, front boulders, back blocks, clouds wrapping the summits.
- Tertiary: bolt, glow jambs, tunnel frame, sign + icons, lanterns, grass tufts.

## 4. Signature features

1. Lightning bolt from inside the summit cloud down the front face to the tunnel, 3 zigzags, full length (Z 7.5 -> 2.5).
2. Hexagonal tunnel with glowing chevron jambs on both sides.
3. Wooden two-board sign with mushroom icon and hanging lanterns above the tunnel.
4. Puffy low-poly clouds capping both peaks.

## 5. Style

Stylized low-poly: large planar facets (rock blocks are chunky columns with flat chamfered tops), crisp facet edges with soft shading, nothing noisy. Purple rock (0.42, 0.36, 0.75), lavender-white clouds, saturated yellow-orange glow, warm brown wood, yellow grass.
