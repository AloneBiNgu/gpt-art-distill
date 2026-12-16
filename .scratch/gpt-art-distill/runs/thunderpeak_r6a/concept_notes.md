# Thunderpeak — concept notes

Concept: `concepts/thunderpeak.png`, 1536x1024. Measured with PIL on a 50 px grid overlay (`scratch/grid_full.png`, `scratch/bolt_zoom.png`).
Foreground bbox (incl. clouds): x 198-1351, y 21-932 → W 1153 px, H 911 px, **W:H = 1.27**. Ground line y ≈ 930.
Model scale: 1 px = 0.011 m → asset ≈ 12.7 m wide, 10.0 m tall (cloud top). X = (px-775)·0.011, Z = (930-py)·0.011, front = -Y.

## 1. Components
- **Main peak** (tall, right of centre) — primary.
- **Left peak** (shorter, left) — primary.
- **Rock chunks**: big faceted blocks stacked as ledges around both peaks (left 4-tier staircase, central ledge slab the bolt crosses, right shoulder, right big block, right column, front boulders) — secondary.
- **Clouds**: 3 (main summit cloud, left-peak cloud, small right cloud) — secondary.
- **Lightning bolt**: glowing zig-zag from main summit to the sign — signature.
- **Tunnel frame strokes**: 2 glowing bracket strips flanking the tunnel — signature (bolt continues below the sign).
- **Tunnel**: dark arched opening at the base, centre-left — signature.
- **Sign**: wooden two-tier sign above tunnel (gabled top panel with mushroom icon, lower plank with hourglass + dashes, rivets, end posts) — tertiary/prop.
- **Lanterns**: 2, hanging under the sign plank — tertiary.
- **Grass tufts**: 7 yellow tufts on ledges and ground — tertiary.

## 2. Proportion sheet (fractions of W from left, of H from ground)
| Feature | px | fraction | metres |
|---|---|---|---|
| Overall W:H | 1153 x 911 | 1.27 | 12.7 x 10.0 |
| Rock base span | x 225-1305 | 0.02-0.96 | X -6.05..5.85 |
| Main peak apex (rock, under cloud) | (930,150) | x 0.635, h 0.856 | X 1.7, Z 8.6 |
| Left peak apex | (565,265) | x 0.318, h 0.73 | X -2.3, Z 7.3 |
| Saddle between peaks | (685,350) | h 0.64 | X -1.0, Z 6.4 |
| Main cloud | x 685-1112, y 21-215 | h 0.785-1.0 | X -1.0..3.7, Z 7.9..10.0 |
| Left cloud | x 405-685, y 195-315 | h 0.675-0.807 | X -4.1..-1.0, Z 6.8..8.1 |
| Right small cloud | x 965-1145, y 265-335 | h 0.65-0.73 | X 2.1..4.1, Z 6.55..7.3 |
| Tunnel opening | x 660-870, top y 655, spring y 720 | w 0.18, h 0.30 | X -1.27..1.05, Z 0..3.0 |
| Sign lower plank | x 638-880, y 570-650 | | X -1.5..1.16, Z 3.08..3.96 |
| Sign gable panel | x 652-868, eave y 515, ridge y 485 | | X -1.35..1.02, Z 3.96..4.9 |
| Lanterns | centres x 685 / 830, y 668-745 | | X -0.99 / 0.6, Z 2.05..2.9, w 0.44 |
| Bolt (main) | (900-944,160) → tip (920,535) | h 0.85 → 0.43 | Z 8.6 → 4.3 |
| Frame strokes | L (650,650)-(590,738)-(648,900); R (880,650)-(938,742)-(880,900) | w ≈ 38 px | 0.42 m wide |
| Right flank outline | (1090,330)(1140,450)(1210,580)(1250,650)(1290,780)(1305,880) | | |
| Left outline | (470,330)(420,450)(330,545)(290,640)(250,740)(225,880) | | |

Bolt outline polygon (px): (900,160) (942,160) (865,256) (975,254) (775,452) (920,535) (645,456) (905,282) (790,280).
→ 3 diagonal bands joined by 2 horizontal steps (2 zig-zags), widths ≈ 45-60 px (0.5-0.65 m), ends in a point behind the sign's right edge.

## 3. Hierarchy
- Primary: main peak, left peak.
- Secondary: ~20 big overlapping rock chunks (ledges/tiers/shoulders), ~15 mid blocks, 3 clouds.
- Tertiary: sign (+icons, rivets), 2 lanterns, 7 grass tufts. Bolt + frame strokes are signature strips on the surface.

## 4. Signature features
1. Lightning bolt from the main summit (under the cloud) down to the sign, 2 zig-zags, full length (Z 8.6 → 4.3).
2. Glowing bracket strokes framing the tunnel, from under the sign to the ground.
3. Dark arched tunnel at the base, centre-left, with depth.
4. Two cloud-capped peaks, main peak taller and right of centre.

## 5. Surface style per component
- Rock (peaks, chunks): **hard faceted** — big flat planes, chamfered edges, angular outline.
- Clouds: **round low-poly** — soft round outline, visible medium planes, no hard creases.
- Bolt + frame strokes: **hard faceted** strip following facets.
- Sign wood: **hard faceted** (cut wood, small bevels); icons hard.
- Lanterns: **hard faceted** metal/glass.
- Grass: **round low-poly** curved blades.
