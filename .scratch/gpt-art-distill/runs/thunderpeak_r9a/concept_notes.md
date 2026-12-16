# Thunderpeak concept notes

Concept 1536x1024. Foreground (excluding faint ground shadow) spans px x 223..1305, y 23..920.
World mapping used: 1 px = 0.01 m, x = (px - 764) / 100, z = (920 - py) / 100, front = -Y.

## 1. Components
- Main peak (tall right-centre pyramid), left peak (smaller pyramid) — primary.
- Front body: big faceted chunks around/above the tunnel, left stepped ledges (3 steps), right stepped blocks (3 steps), front boulders, back fill — secondary.
- Clouds x3: summit cloud (main peak), left-peak cloud, small cloud hugging the main peak's right slope.
- Lightning bolt (emissive) from under the summit cloud down to the sign.
- Tunnel: opening with dark recess, glowing chevron jambs ("<" left, ">" right) on a frame.
- Sign: lower plank board (hourglass + dashes) on top of the opening, upper gabled board with a mushroom icon, side posts, rivets.
- Lanterns x2 hanging below the lower board.
- Grass tufts x7 (yellow).

## 2. Proportion sheet (px -> world)
- Overall W:H = 1082:897 = 1.21 (incl. clouds). Asset ~10.8 m wide, 9.0 m tall.
- Summit cloud top: 1.00 H at x frac 0.63 (px 909). Cloud spans px x 690..1110, y 23..215 -> x -0.74..3.46, z 7.05..8.97 (W:H 2.2).
- Main peak rock tip (hidden in cloud) ~px (905, 130) -> (1.4, 7.9); 0.88 H.
- Left peak tip ~px (560, 255) -> (-2.0, 6.65); 0.74 H. Left cloud px 400..685, y 195..335 -> x -3.6..-0.8, z 5.85..7.25.
- Small right cloud px 965..1145, y 268..335 -> x 2.0..3.8, z 5.85..6.5.
- Valley between peaks px (680, 350) -> z 5.7.
- Silhouette widths (fraction of W from left edge): z 0.84H: 0.42..0.79; 0.67H: 0.18..0.82; 0.51H: 0.16..0.84; 0.35H: 0.10..0.88; 0.18H: 0.04..0.94.
- Left steps (top z): 3.8 (px 330-480), 2.6 (px 270-330), 1.4 (px 240-310). Right steps: 4.5 at x 3.9, 3.7 at x 4.6, 1.6 front block.
- Tunnel opening px x 660..870, widest 620..905 at y 728, top y 655, floor y 905 -> x -1.0..1.0 (knee +-1.3), z 0..2.65. Opening ~2.0 W x 2.65 H (0.19 W x 0.30 H).
- Glow jambs: centreline left (647,665)->(603,728)->(655,895); right (870,665)->(916,728)->(866,895); width ~0.4 m.
- Sign: upper gabled board px 650..870, y 485..570; lower board px 638..880, y 570..650 -> x -1.26..1.16, z 2.7..4.35.
- Lanterns at px x 683 / 833, y 660..745 -> x -0.81 / 0.69, z 1.75..2.6.
- Bolt centreline px: (910,155) -> (835,250) -> (950,268) -> (700,455) -> (790,478) -> (880,560) (behind sign). 5 segments, width ~0.4 m, total ~7.6 m.
- Grass tufts px: (415,445), (635,385), (415,630), (510,885), (960,895), (1045,545), (1160,725).

## 3. Hierarchy
- Primary: main peak, left peak, front body mass.
- Secondary: ledge/step chunks, front boulders, clouds, tunnel frame.
- Tertiary: sign, lanterns, grass, rivets/icons, glow strips.

## 4. Signature features
1. Zigzag lightning bolt from the summit cloud down the main peak face to the sign (full length, 5 segments).
2. Tunnel with glowing chevron jambs under the sign, dark deep recess.
3. White low-poly clouds capping both peaks (+ small side cloud).
4. Two-peak purple faceted mountain built of big chamfered blocks stepping down left and right.

## 5. Surface style
- Rock (peaks, chunks, tunnel frame): hard faceted — big flat planes, chamfered edges. Sharp by angle 35 deg.
- Clouds: round low-poly — round outline, medium planes visible, no hard creases. Sharp 20 deg.
- Sign / lanterns: hard props, bevelled planks. Sharp 35 deg.
- Grass: simple tapered blades (hard), bolt / glow: raised strips following the facets.
