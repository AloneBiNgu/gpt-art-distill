# thunderpeak — concept notes

Concept: `concepts/thunderpeak.png`, 1536 x 1024 px, cream background (0.99, 0.93, 0.87).
Measured with PIL (foreground = colour distance > 0.04 from the border colour, yellow = R>0.9, G>0.75, B<0.45).
Model scale: 100 px = 1 m. x = (px - 766) / 100, z = (935 - py) / 100. Ground at py 935.

## 1. Components
- Main peak (tall, right of centre) — rock
- Left peak (lower, back-left) — rock
- Rock chunks: front ridge slab (bolt runs across it), portal block around the tunnel, left tiers, right tiers, foot boulders, back/side chunks — rock
- Tunnel opening (cut into the portal block, dark interior)
- Lightning bolt from the main summit (under the cloud) down to the sign — glow
- Two glowing frame legs left/right of the tunnel (the bolt continuing round the opening) — glow
- Sign: lower board (hourglass + dashes), upper gabled board (mushroom icon), trims, rivets — wood + icons
- 2 lanterns hanging under the lower board — metal + glow
- 3 clouds: big one on the main summit, one on the left summit, a small one on the main peak's right flank
- 7 grass tufts on ledges and at the foot

## 2. Proportions (px on concept -> m)
- Body (rock) width at base: px 222..1310 = 10.9 m. Total height incl. cloud: py 24..935 = 9.1 m. W:H = 1.20.
- Main peak apex (hidden by cloud): ~(905, 120) -> x 1.4, z 8.15 = 0.90 of total height. Right flank slope dx/dz 0.62, left flank ~0.9.
- Left peak apex (under cloud): ~(555, 265) -> x -2.1, z 6.7 = 0.74 of total height. Left flank slope ~0.94.
- Outline right side (x at z): z4.85 x3.64; z3.15 x4.57; z2.25 x5.09; z1.05 x5.37.
- Outline left side: z4.95 x-3.74; z4.35 x-4.21; z3.15 x-4.66; z2.25 x-5.12; z1.05 x-5.44.
- Clouds: main x -0.76..3.48, z 7.2..9.1 (0.39 W x 0.21 H); left x -3.66..-0.76, z 5.95..7.4; right small x 1.99..3.79, z 6.0..6.7.
- Tunnel opening (inner edge of glow, hexagonal / slanted jambs): top (-1.06, 2.85)-(0.94, 2.85), widest at z 2.05 (-1.49..1.37), ground (-1.14..1.04). Height 2.85 m = 0.31 H, width ~2.2-2.9 m = 0.2-0.27 W. Centre x -0.06.
- Glow legs: ~0.17-0.3 m wide strips just outside the jambs, from ground to the sign.
- Sign: lower board x -1.29..1.14, z 2.85..3.65; upper gabled board x -1.21..1.04, z 3.65..4.47 (gable peak at centre). Centre x -0.08.
- Lanterns: hang from lower board at x -0.81 and 0.67, z 2.85 -> 1.9.
- Bolt centre-line: (1.48, 7.70) -> (0.69, 6.77) -> (1.84, 6.67) -> (-0.61, 4.80) -> (1.19, 3.90) -> behind sign (1.0, 3.75). Width ~0.35 m. 4 straight runs, 3 zigzag turns before the sign.
- Grass tufts: (-3.46, 4.85), (-1.26, 5.5), (-3.46, 3.05), (-2.61, 0.45), (2.74, 3.9), (3.94, 2.05), (1.94, 0.4).
- View: slightly above (tops of the tiers visible), roughly frontal.

## 3. Hierarchy
- Primary: main peak, left peak, front ridge + portal block (the front mass with the tunnel).
- Secondary: rock chunks / tiers (left and right stepped ledges, foot boulders), clouds, tunnel opening, bolt.
- Tertiary: sign boards and icons, lanterns, grass tufts, rivets.

## 4. Signature features
1. Zigzag lightning bolt from the main summit (cloud base) down to the sign — full length, 3 turns.
2. Glowing tunnel at the foot, slanted hexagonal jambs framed by glow legs, dark deep interior.
3. Two purple faceted peaks, each capped by a white low-poly cloud (plus the small side cloud).
4. Wooden two-tier sign over the tunnel with two hanging lanterns.

## 5. Surface style
- Rock (peaks, chunks): hard faceted — large flat planes, hard creases, angular outline. Sharp by angle 35°.
- Clouds: round low-poly — soft round outline with visible medium planes. Sharp by angle 20°.
- Sign wood: hard faceted (cut wood, bevelled). Sharp 35°.
- Lanterns: hard faceted (metal, hex body). Sharp 35°.
- Bolt / glow legs: hard faceted raised strips following rock facets.
- Grass: thin closed blades, smooth.
