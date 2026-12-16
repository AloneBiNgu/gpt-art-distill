# Thunderpeak — concept notes

Concept: `concepts/thunderpeak.png`, 1536 x 1024 px, near-front view from slightly above.
Measured with a PIL script (colour distance to the cream border > 0.04 = foreground).

## 1. Components

| Component | Objects | Notes |
|---|---|---|
| Main peak | `peak_01` | tall faceted cone, right of centre, summit under the big cloud |
| Left peak | `peak_02` | lower faceted cone, left, summit under the left cloud |
| Rock chunks | `rock_NN` | big stepped blocks with bevelled flat tops wrapping the base, front, sides, back |
| Clouds | `cloud_01..03` | big cloud on the summit, cloud on the left peak, small cloud on the right flank |
| Lightning bolt | `bolt_01` | glowing zigzag from the summit down to the sign |
| Tunnel frame glow | `bolt_02`, `bolt_03` | the bolt forks into two kinked glowing jambs framing the tunnel |
| Tunnel | cut into the rock (dark material on the cut faces) | hexagonal "<  >" opening, recessed |
| Sign | `sign_01` (gabled top panel + lower plank + corner brackets), `emblem_01` (mushroom), `emblem_02` (hourglass + dashes) | wood sign over the tunnel |
| Lanterns | `lantern_01`, `lantern_02` | hang under the sign at both sides of the opening |
| Grass | `grass_01..07` | yellow tufts on ledges |

## 2. Proportion sheet (px on the concept; W = rock+cloud width 1079 px, H = height 890 px)

Bounding box without the ground shadow: x 228-1307, y 25-915. **W : H = 1.21.**
Model scale: H = 10 m -> 89 px/m, W = 12.1 m. X = (px - 766)/89, Z = (915 - py)/89.

| Feature | px | fraction | metres |
|---|---|---|---|
| Main summit (rock tip) | (905, 155) | x 0.63 W, 0.85 H | X 1.55, Z 8.55 |
| Main cloud | x 683-1112, y 25-215 | 0.42-0.82 W, 0.79-1.0 H | X -0.9..3.9, Z 7.9..10.0 (2.3:1) |
| Left peak tip | (548, 272) | x 0.30 W, 0.72 H | X -2.45, Z 7.2 |
| Left cloud | x 400-686, y 195-340 | 0.16-0.43 W, 0.65-0.81 H | X -4.1..-0.9, Z 6.5..8.1 (2:1) |
| Small cloud | x 965-1145, y 265-335 | 0.68-0.85 W, 0.65-0.73 H | X 2.2..4.3, Z 6.5..7.3 |
| Saddle between peaks | (680, 360) | x 0.42 W, 0.62 H | X -1.0, Z 6.2 |
| Left outline steps | (264,678) (336,528) (408,473) (504,321) | | Z 2.7 / 4.3 / 5.0 / 6.7 |
| Right outline steps | (1150,459) (1200,549) (1248,654) (1296,812) | | Z 5.1 / 4.1 / 2.9 / 1.2 |
| Base width | x 250-1305 | 0.98 W | X -5.8..6.05 |
| Tunnel opening (inner) | top y 655 x 665-855, widest y 730 x 622-898, base x 655-868 | 0.26 W wide, 0.29 H tall | top Z 2.9, kink Z 2.1, width 2.2 / 3.1 / 2.4 m |
| Sign | x 638-880, y 488-650 | 0.38-0.61 W, 0.30-0.48 H | top panel X -1.3..1.1 Z 3.85..4.8, plank X -1.45..1.3 Z 3.2..3.85 |
| Lanterns | x 683 and 830, y 665-745 | 0.42 / 0.56 W | X -0.93 / 0.72, Z 1.9..2.8 |
| Bolt width | 25-35 px across the stroke | 0.03 W | 0.36 m |

Bolt centreline (5 segments above the sign, measured from the yellow mask):
(911,150) -> (838,252) -> (937,268) -> (700,455) -> (830,492) -> (880,545) -> behind the sign plank.
Jambs (each a 2-segment kink): left (652,655)->(605,730)->(645,895); right (866,655)->(913,730)->(875,895).

Grass tufts at (632,380) (415,440) (420,620) (500,890) (1040,545) (1160,720) (960,890).

## 3. Hierarchy

- **Primary:** main peak, left peak (they make the outline top).
- **Secondary:** the stepped rock chunks (front, sides, back), the three clouds, the tunnel opening.
- **Tertiary:** bolt and jamb strokes, sign and emblems, lanterns, grass tufts.

## 4. Signature features

1. The lightning bolt running the whole way from the summit (under the cloud) down to the sign, with its zigzag kinks, then forking into the two glowing jambs that reach the ground.
2. The recessed dark tunnel with the slanted "<  >" outline.
3. The cloud caps sitting on both peaks.
4. The wooden sign with the mushroom emblem and two lanterns over the tunnel.

## 5. Surface style

| Component | Style | Why |
|---|---|---|
| Peaks, rock chunks | **faceted** | flat planes, hard creases, bevelled block tops |
| Bolt / jambs | faceted strip | hard-edged stroke on the facets |
| Sign, emblems, lantern frames | faceted (cut wood, metal) | |
| Clouds | **soft** | rounded lobe outline; the concept draws them low-poly, so they keep a low tri count but are shaded smooth |
| Grass | soft single-sided cards | |
