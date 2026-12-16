# Mushroom house — concept notes

Concept 1369x1149 px; foreground bbox x 42..1327, y 20..1103 → W 1285, H 1083, **W:H = 1.19**.
Scale: total height 6.0 m → 1 px = 0.00554 m. World x = (px − 685)·0.00554, z = (1103 − py)·0.00554. Front = −Y.

## 1. Components
| Component | Object(s) |
|---|---|
| Main cap (red dome, rolled rim) | mushroom_cap_01 |
| Main gills (thick radial fins under cap) | mushroom_gills_01 |
| Trunk (fluted stem, flared root base) | mushroom_trunk_01 |
| Tunnel opening + layered arch frame + floor | (cut in trunk), mushroom_tunnel_frame_01, mushroom_tunnel_floor_01 |
| Side mushroom right (medium) cap/gills/stem | mushroom_cap_02, mushroom_gills_02, mushroom_stem_02 |
| Side mushroom left (small) cap/gills/stem | mushroom_cap_03, mushroom_gills_03, mushroom_stem_03 |
| Cream spots (raised pads) | mushroom_spot_01..NN |
| Sign: arched upper board, lower plank board, frame rails, corner plates, icons | mushroom_sign_* |
| Lanterns ×2 (hook, cap, glass, base) | mushroom_lantern_01/02 (+ parts) |
| Base rocks ×4 | mushroom_rock_01..04 |
| Tiny mushrooms ×3 | mushroom_tiny_cap/stem_01..03 |
| Leaf clumps ×4 | mushroom_leaves_01..04 |

## 2. Proportion sheet (fractions of W from left, H from top; metres)
- Overall W:H 1.19 → 7.1 m × 6.0 m.
- Main cap: peak at x 0.55 W (px ~750, +0.36 m), top z 6.0. Widest at left x 0.0 (py 470, z 3.5) and right x 1.0 (py 320, z 4.34) → cap rolled ~6–7° (left side lower). Width = full W (≈7.1 m, R ≈ 3.55). Dome height above widest point ≈ 2.1 m. Rim thickness (red band) ≈ 0.35–0.45 m, rolled.
- Silhouette widths of cap: y 0.023 → 0.43–0.66; 0.115 → 0.29–0.80; 0.208 → 0.17–0.97; 0.30 → 0.045–1.0; 0.39 → 0.0–0.93.
- Gills visible from cap underside to stem top (stem/cap junction py ~510 → z 3.3).
- Trunk: radius ≈ 1.1–1.15 m at z 2.3–3.0 (px 470..890), flares to base px 200..1140 → x −2.68..+2.52 (r ≈ 2.6) at z 0. Flutes/grooves run vertically, deepening into roots at base.
- Right side mushroom: cap px 840..1265 (x 0.62–0.95 W), top py 445 (0.39 H), rim py 690 (0.62 H) → centre x +2.03, top z 3.65, rim z 2.3, R ≈ 1.18 m. Stem enters trunk at x ≈ +1.4, z ≈ 1.5.
- Left side mushroom: cap px 152..440 (x 0.086–0.31 W), top py 570 (0.51 H), rim py 730 (0.65 H) → centre x −2.15, top z 2.95, rim z 2.07, R ≈ 0.8 m. Stem enters trunk at x ≈ −1.3, z ≈ 1.6.
- Tunnel: outer frame px 485..845 (x 0.35–0.63 W → −1.1..+0.89 m), frame top py 810 (z 1.62). Inner dark opening px 545..780 (−0.78..+0.53 m, width 1.31, centre −0.12), top z 1.35, round arch, floor at z 0.
- Sign: upper arched board px 530..800, py 598..705 → x −0.86..+0.64, z 2.2..2.8 (mushroom icon). Lower board px 510..815, py 703..812 → x −0.97..+0.72, z 1.61..2.22 (hourglass + 4 dashes, yellow). Corner plates on lower board.
- Lanterns: hang under lower board at px 555 / 775 → x −0.72 / +0.50, z 1.07..1.60.
- Spots main cap: big spot centre px (800,140) → x +0.64, z 5.4, ⌀ ≈ 1.9 m (wide oval on the top). Left spot centre px (322,278) → x −2.0, z 4.57, ⌀ ≈ 0.95 m. Right side mushroom spot px (1143,510) ⌀ 0.6 m; left side mushroom spot px (261,600) ⌀ 0.5 m.
- Base: rocks left px 225..300 / 410..465, right px 870..960; tiny mushrooms left px 300..365, 340..440 (h ≈ 0.6 m), right px 940..1015; leaf clumps left side (px 178..300, py 830..960), left base, right side (px 1030..1145, py 820..960), right base (px 860..1090).

## 3. Hierarchy
- Primary: main cap, trunk.
- Secondary: gills, two side mushrooms, tunnel opening + frame, root flare.
- Tertiary: spots, sign, lanterns, rocks, tiny mushrooms, leaves.

## 4. Signature features
1. Huge red cap with large cream raised spots (big oval on top, smaller one left), thick rolled rim, rolled ~6° to the left.
2. Thick radial gills under every cap.
3. Arched dark tunnel in the flared fluted trunk with layered arch frame, sign above with two lanterns hanging.
4. Two side mushrooms (bigger on the right, smaller lower on the left) growing out of the trunk.

## 5. Surface style
- Caps (all): round low-poly — round outline, visible medium planes, no hard creases → 16–20 segs, sharp at ~20°.
- Spots: smooth raised pads.
- Gills: smooth rounded fins.
- Trunk + stems: smooth, carved flutes → 32 segs, no sharp edges.
- Tunnel frame: smooth rounded rings.
- Sign wood + plates: hard faceted (cut wood) → sharp at 35°.
- Lanterns: hard faceted metal + glow.
- Rocks: round low-poly pebbles.
- Leaves: smooth closed leaves in clumps.
