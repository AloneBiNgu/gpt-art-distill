# Mushroom house — concept notes

Concept: `concepts/mushroom.png`, 1369 x 1149 px. Foreground bbox x 42..1327, y 18..1099.
Scale: 180 px = 1 m (total height 1081 px -> 6.0 m). x0 = 670 px (tunnel centre) -> x = 0; ground y = 1099 px -> z = 0.

## 1. Components
| Component | Object(s) |
|---|---|
| Main cap (red, rolled rim) | `mushroom_cap_01` |
| Main gills (cream radial fins under cap) | `mushroom_gills_01` |
| Trunk (cream wood, fluted, flared roots, tunnel cut) | `mushroom_trunk_01` |
| Tunnel frame (rolled arch lip, 2 rings) | `mushroom_tunnelframe_01` |
| Side mushrooms L / R (cap, gills, stem growing out of trunk) | `mushroom_sidecap_01/02`, `mushroom_sidegills_01/02`, `mushroom_sidestem_01/02` |
| Cap spots (raised cream pads) | `mushroom_spot_01..` |
| Sign: upper arched board + mushroom icon, lower board + hourglass + dashes, light-wood frame + metal corner plates | `mushroom_signboard_01/02`, `mushroom_signframe_01/02`, `mushroom_signicon_01..03` |
| Lanterns (2, hanging under lower board) | `mushroom_lantern_01/02` |
| Tiny mushrooms at base (3) | `mushroom_tinymush_01..03` |
| Rocks at base | `mushroom_rock_01..` |
| Leaf clumps (left side, left front, right side, right front, back) | `mushroom_leaves_01..` |

## 2. Proportion sheet (pixels -> metres)
- Overall width : height = 1285 : 1081 = 1.19 : 1  (7.14 m x 6.0 m).
- Main cap: peak y 21 (z 5.99, 1.00 H) at x 750 (+0.45 m, peak right of centre). Left extreme x 45 (-3.48 m) at y 470 (z 3.49); right extreme x 1327 (+3.65 m) at y 360 (z 4.10) -> cap tilted, right side higher. Cap width 7.13 m = 1.0 W. Rim lowest (left) y 555 (z 3.0). Rim band thickness ~40 px (0.22 m). Gills visible y 380..520 below the front rim (0.75 m tall band).
- Trunk: top width at z 2.8 ~2.3 m (r 1.18), z 2.2 r ~1.45, z 1.6 r ~2.0, z 1.0 r ~2.25, base z 0.1 r ~2.55 (x 230..1130). Concave root flare, vertical grooves stronger at base.
- Left side mushroom: cap x 153..440 (-2.86..-1.28, w 1.6 m = 0.22 W), y 570..730 (z 2.05..2.94); tilted outward (left) ~15 deg. Stem from trunk (x -1.4, z 1.4) up-left to cap.
- Right side mushroom: cap x 840..1265 (+0.94..+3.3, w 2.36 m = 0.33 W), y 445..690 (z 2.27..3.63); tilted outward ~10 deg. Stem from trunk (x +1.1, z 1.5) up-right.
- Tunnel: inner dark x 557..781 (w 1.24 m = 0.17 W), top y 821 (z 1.54 = 0.26 H); outer frame x 485..845 (w 2.0 m), top y 810 (z 1.6). Round arch, jambs flare slightly at the base.
- Sign: upper board x 530..800 (-0.78..+0.72), y 598..705 (z 2.19..2.78), arched top. Lower board x 510..815 (-0.89..+0.81), y 700..812 (z 1.6..2.2). Lower board sits on the arch top.
- Lanterns: centres x 555 / 775 (-0.64 / +0.58), y 830..910 (z 1.05..1.5), hung from the lower board.
- Spots: top spot centre (800,123) -> (+0.72, z 5.42), 400 x 206 px (2.2 x 1.15 m projected); left spot centre (308,262) -> (-2.01, z 4.65), 0.96 x 0.8 m; right side-cap spot (1153,495) -> (+2.68, z 3.36), 0.62 x 0.39 m; left side-cap spot (240,594) -> (-2.39, z 2.8), 0.45 x 0.27 m.
- Base dressing: rocks x -2.4..-2.05 (0.4 m), x -1.4..-1.15 (0.28 m), x +1.1..+1.55 (0.45 m); tiny mushrooms at x -1.55 (cap 0.55 m), -1.9 (0.35 m), +1.7 (0.33 m); leaf clumps left-side x -2.75..-2.05 z 0.8..1.5, left-front x -2.3..-1.67 z 0..0.83, right-side x 2.0..2.64 z 0.77..1.55, right-front x 1.05..2.33 z 0..0.83.

## 3. Hierarchy
- Primary: main cap, trunk.
- Secondary: gills, side mushrooms (caps, gills, stems), tunnel opening + frame, root flare.
- Tertiary: spots, sign boards/frame/icons, lanterns, rocks, leaf clumps, tiny mushrooms.

## 4. Signature features
1. Huge red cap with cream spots (big oval spot top-right, smaller one on the left slope), rim rolled and thick, tilted so the right side is higher.
2. Radial cream gills fanning from the trunk to the rim, clearly visible under the front of the cap.
3. Round-arched dark tunnel at the trunk base with a raised rolled frame, two lanterns flanking it.
4. Two-tier wooden sign above the tunnel (mushroom icon, hourglass + dashes), plus two smaller red mushrooms growing out of the trunk sides.

## 5. Surface style
| Component | Style | Why |
|---|---|---|
| Main cap, side caps, tiny caps | soft | curved outline, rolled rim; the paint shows faint large planes but the silhouette and rim are round |
| Gills | soft | flowing fins |
| Trunk, stems | soft | smooth flowing wood grain, curved outline |
| Spots | soft | raised rounded pads |
| Tunnel frame | soft | rolled lip |
| Rocks | soft | rounded smooth pebbles in the concept, no hard creases |
| Leaves | soft | curved leaf cards |
| Sign boards, sign frame, icons | faceted | cut wood planks, hard edges |
| Lanterns | faceted | metal / glass box, hard edges |
