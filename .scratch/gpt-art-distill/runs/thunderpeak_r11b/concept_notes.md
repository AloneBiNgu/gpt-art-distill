# thunderpeak – concept notes

Measured on `concepts/thunderpeak.png` (1536x1024) with `scratch/measure.py`.
Rock+cloud bbox (no ground shadow): x 222..1310 px, y 20..915 px -> W:H = 1088:895 = 1.22.
Model scale: total height 8.0 m (s = 0.00894 m/px), x = (px-766)*s, z = (915-py)*s. Front = -Y.

## Components
- peak_01 main peak (right of centre), peak_02 left peak
- rock_NN: ~40 faceted chunks (ledges/blocks around the base, front, sides, back)
- cloud_01 main summit cloud, cloud_02 left peak cloud, cloud_03 small right cloud
- bolt_01 lightning bolt summit -> sign; bolt_02 / bolt_03 glowing chevron jambs framing the tunnel
- tunnel: opening cut into the front rocks (dark recess), tunnel_frame_01 wooden lintel beam
- sign_board_01 (gabled upper board, trim, rivets, mushroom icon), sign_plank_01 (lower plank, trim, rivets, hourglass + dashes)
- lantern_01, lantern_02 hanging under the lintel
- grass_01..07 yellow tufts

## Proportions (targets, model metres)
- overall width 9.7 (x -4.85..4.85), height 7.9 to cloud top; rock alone to 6.9.
- outline half-widths: z0 ±4.85, z1 ±4.75, z2.25 -4.44/+4.42, z3.07 -4.0/+3.96, z3.9 -3.5/+3.66, z4.3 ±3.28, z4.7 -2.8/+3.1
- main peak tip x 1.25, z 6.9 (0.86 H), under the main cloud. Right ridge (1.73,6.66)->(3.0,4.4), shoulder (3.25,4.1)
- left peak tip x -1.84, z 5.8 (0.73 H). Saddle x -0.72, z 5.05. Left ridge down to (-3.1,4.3)
- main cloud x -0.74..3.10, z 6.26..7.87 (3.84 x 1.61); left cloud x -3.27..-0.71, z 5.07..6.52 (2.56 x 1.45); small cloud x 1.81..3.39, z 5.17..5.81 (1.58 x 0.64)
- tunnel opening (inside the jambs), hexagon: bottom x -0.85..0.78, widest x -1.33..1.20 at z 1.67, top x -0.94..0.83 at z 2.3 -> 0.26 W wide, 0.29 H tall, centred x≈-0.05
- jambs (bolt frame) width 0.27: left (-1.08,2.24)->(-1.48,1.67)->(-0.99,0.09); right (0.97,2.24)->(1.35,1.67)->(0.93,0.09)
- sign upper board x -1.04..0.93, z 3.08..3.58, gable apex z 3.84; plank x -1.14..1.02, z 2.37..3.08
- lanterns hang at x -0.72 and 0.59; body z 1.52..2.15
- bolt centreline (x,z): (1.35,6.9) (1.29,6.62) (0.40,5.70) (1.72,5.80) (0.80,4.83) (-0.90,4.08) (0.05,3.97) (1.02,3.42) (1.0,3.0); width ~0.3, 3 diagonal strokes + 2 returns
- grass tufts at (-3.14,4.2) (-1.17,4.74) (2.54,3.31) (-3.09,2.59) (3.52,1.70) (-2.33,0.2) (1.78,0.1)

## Hierarchy
- Primary: main peak, left peak, the broad stepped base mound.
- Secondary: big rock chunks/ledges (left column, slab under the bolt, right shoulder blocks, front boulders), clouds, tunnel opening.
- Tertiary: sign boards, rivets, icons, lanterns, grass tufts, pebbles.

## Signature features
1. Lightning bolt from under the summit cloud down to the sign, 3 diagonal zigzags, then continuing as the two glowing chevron jambs framing the tunnel down to the ground.
2. Tunnel with chevron (slanted) sides, deep dark recess, wooden sign above with two hanging lanterns.
3. Two purple peaks of unequal height capped with puffy low-poly clouds (+ small side cloud).

## Surface style
- Rock (peaks, chunks): hard faceted -> sharp 35°.
- Clouds: round low-poly (visible medium planes, soft outline) -> metaball merge, decimate, sharp ~20°.
- Grass: round low-poly blades.
- Sign wood, lanterns, bolt strip: hard faceted (cut wood / metal / chamfered strip).
