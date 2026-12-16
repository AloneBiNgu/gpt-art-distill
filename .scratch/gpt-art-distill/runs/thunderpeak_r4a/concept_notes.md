# thunderpeak – concept notes

Concept: `concepts/thunderpeak.png`, 1536×1024. Model extents in the image (rock + clouds, shadow excluded):
x 222–1310 px, y 30 (main cloud top) – 915 px (ground). Width : height = 1088 : 885 = **1.23 : 1**.
Scale: total height 10 m → 1 px = 0.0113 m; width 12.3 m. Centre x = 766 px. Ground z = 0, front = -Y.
(The tool's foreground bbox is 189–1359 × 20–939 because the soft ground shadow counts as foreground.)

## 1. Components
| Component | Objects |
|---|---|
| Main peak (right, tall) | `thunderpeak_peak_01` |
| Left peak (lower) | `thunderpeak_peak_02` |
| Rock chunks (terraced blocks around both peaks, front, sides and back) | `thunderpeak_rock_NN` |
| Clouds: main summit cloud, left summit cloud, small right cloud | `thunderpeak_cloud_01..03` |
| Lightning bolt: summit → sign, and the two glowing chevrons framing the tunnel | `thunderpeak_bolt_01..03` |
| Tunnel opening (cut into rock, dark recess) + wooden inner frame | cut in rocks, `thunderpeak_tunnelframe_01` |
| Sign board (roof panel + plank, frame beams, rivets) | `thunderpeak_sign_01` |
| Sign emblems (cream mushroom, yellow hourglass, yellow dashes) | `thunderpeak_signemblem_01` |
| Lanterns (2, hanging under the sign) | `thunderpeak_lantern_01..02` |
| Grass tufts (7) | `thunderpeak_grass_01..07` |

## 2. Proportion sheet (px → fraction of model W=1088, H=885, origin bottom-left x=222, y=915)
- Main peak rock apex ≈ (905, 115): x 0.63, height 0.90 (hidden in cloud; visible rock to 0.88).
- Main cloud: x 683–1112 (0.42–0.82), y 30–215 → height 0.79–1.00. 4.85 m × 2.1 m.
- Left peak apex ≈ (575, 268): x 0.32, height 0.73.
- Left cloud: x 398–687 (0.16–0.43), height 0.65–0.81. 3.3 m × 1.6 m.
- Right small cloud: x 966–1146 (0.68–0.85), height 0.63–0.73. 2.0 m × 1.0 m.
- Valley between peaks ≈ (690, 370): height 0.62.
- Right silhouette: (1000,135) → (1130,420) → (1200,465) → (1250,640) → (1310,880).
- Left silhouette: (575,270) → (445,410) → (330,480) → (300,630) → (262,645) → (225,880).
- Tunnel dark opening: x 650–878 (0.39–0.60) at the floor, narrowing to ≈ 690–840 at the arch spring; top y 655 → height 0.29 (2.9 m), width 2.5 m. Shape: tapered jambs + rounded arch. Centred at x 0.50.
- Glow chevrons framing the tunnel: left (668,648)→(597,735)→(640,895); right (858,648)→(935,742)→(885,895); stroke ≈ 40 px.
- Sign: x 637–880 (0.38–0.60), y 487–650 → height 0.30–0.48. Roof panel 650–862 × 487–572; plank 637–880 × 572–650.
- Lanterns: x 685 and 830 (0.43 and 0.56), hanging y 650–745 (height 0.19–0.30).
- Bolt centreline: (925,150) → (812,268) → (950,262) → (670,455) → (765,455) → (900,532) → (865,610) behind sign. Stroke 40–45 px with an orange rim ≈ 7 px. Runs summit cloud → sign, then continues as the two tunnel chevrons to the ground: full height 0.03–0.86.
- Grass tufts at (415,445), (635,385), (420,625), (505,893), (1040,548), (1160,735), (965,905).

## 3. Hierarchy
- Primary: main peak, left peak.
- Secondary: ~20 big terraced rock blocks (tall tapered prisms, sloping bevelled tops), front boulders, clouds, tunnel opening.
- Tertiary: bolt strokes, sign + emblems, lanterns, grass tufts, tunnel frame.

## 4. Signature features
1. Lightning bolt from the summit cloud down to the sign (Z-zigzag: 4 turns), continuing as two glowing chevrons framing the tunnel down to the ground.
2. Tunnel with tapered jambs and a round arch, dark and deep, centred at the base.
3. Two snow-white low-poly clouds capping both peaks (+ one small cloud on the right shoulder).
4. Wooden sign with mushroom emblem above the tunnel, two lanterns hanging under it.

## 5. Surface style
| Component | Style | Reason in concept |
|---|---|---|
| Peaks, rock chunks | **Hard faceted** | large flat planes, hard creases, angular outline |
| Clouds | **Round low-poly** | round soft outline with medium visible planes, no hard creases |
| Bolt strokes | Hard faceted | flat glowing face, bevelled orange rim |
| Sign, tunnel frame, lanterns | Hard faceted (man-made) | cut wood planks, metal |
| Grass | Smooth | curved blades, gradient shading |
