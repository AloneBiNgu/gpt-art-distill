# Mushroom house — concept notes

Concept: `concepts/mushroom.png`, 1369 x 1149 px. Foreground bbox (bg distance > 0.04): x 42..1327, y 18..1099.
Scale used: 1081 px of height = 8.0 m, so s = 0.0074 m/px. X = (px - 684.5) * s, Z = (1099 - py) * s. Front = -Y.

## 1. Components
- Main cap (red, primary) with cream spots (2 visible on the front: big top-right, mid left).
- Main gills: fan of thick rounded cream ribs under the cap, converging on the trunk top.
- Trunk (primary): cream wood-like stalk, narrow under the gills, flaring into a wide base with buttress lobes left and right; soft vertical grooves.
- Tunnel door at the trunk base: round arch, dark recess, rounded concentric frame rings, flat floor.
- Side mushroom left (smaller, lower) and side mushroom right (bigger, higher): each = cap + spot + gills + curved stem growing out of the trunk.
- Sign: upper plank with arched top + mushroom icon; lower board with frame, corner bolts, hourglass + dash line.
- Two lanterns hanging from the lower board on short chains.
- Foliage: leaf clumps on the trunk at left-mid, right-mid, bottom-left, bottom-right.
- Rocks: two at bottom-left, one at bottom-right, a few pebbles.
- Tiny mushrooms: two bottom-left, one bottom-right.

## 2. Proportion sheet (pixels -> fraction of bbox -> metres)
- Overall W:H = 1285 : 1081 = 1.19 : 1 -> 9.5 m x 8.0 m.
- Main cap: x 44..1327 (full width, 9.5 m). Apex y ~22 (h 1.00, x frac 0.56, X +0.6 m). Outer rim extreme left (44, 470) -> Z 4.65; right (1327, 345) -> Z 5.58: cap tilted ~5.6 deg, left side lower. Rim band (rolled) ~60-80 px thick.
  Cap height rim->apex ~ 2.9-3.3 m = 0.38 H. Rim centre line Z ~ 5.1 (0.64 H).
- Gills: visible from rim (front y ~360) down to the trunk junction y ~520 -> Z 4.3 (0.54 H); span x 120..1250 under the cap. ~ 20-26 ribs.
- Trunk: top under gills x 470..850 (2.8 m, 0.30 W); mid (y 740) ~ x 430..900 (3.5 m); base y 1085 x 205..1145 (7.0 m, 0.73 W), base lobes left & right.
- Left side mushroom: cap x 153..440 (2.1 m = 0.22 W, centre X -2.87), top y 570 (Z 3.92, 0.49 H), rim bottom y 725 (Z 2.77). Stem from under cap down-right into the trunk at ~Z 1.9.
- Right side mushroom: cap x 840..1265 (3.15 m = 0.33 W, centre X +2.72), top y 445 (Z 4.84, 0.60 H), rim bottom y 668 (Z 3.19). Stem down-left into trunk at ~Z 2.0.
- Door: outer frame x 485..850 (2.7 m = 0.28 W, centre X -0.13), top y 815 (Z 2.1, 0.26 H); inner dark opening x 545..790 (1.8 m), top y 860 (Z 1.77). Floor Z ~0.05.
- Sign upper plank: x 530..797 (2.0 m), y 598..705 (Z 3.71..2.92). Lower board: x 510..818 (2.3 m), y 702..812 (Z 2.94..2.12).
- Lanterns: X -0.97 and +0.69, body Z 1.40..1.95, hanging from the lower board.
- Spots: main big (800,140) 350x215 px -> X +0.86, Z 7.1, 2.6 x 1.6 m (foreshortened); main left (323,280) 175x150 -> X -2.68, Z 6.06, 1.3 x 1.1 m;
  right cap spot (1143,510) 105x75 -> 0.78 x 0.55 m; left cap spot (260,600) 90x55 -> 0.67 x 0.41 m.
- Ground clutter: bottom-left bush x 255..375, rocks x 230..290 and 410..465, tiny mushrooms x 300..365 / 338..440 (caps y 985..1060);
  bottom-right bush x 865..1090, rock x 870..955, tiny mushroom x 945..1015; side bushes on trunk at x 178..300 / 1025..1145, y 825..960.
- Camera: concept seen from slightly below the cap rim (gill underside visible, front rim appears higher than side extremes).

## 3. Hierarchy
- Primary: main cap, trunk (with base flare).
- Secondary: gills fan, two side mushrooms (cap + stem + gills), base buttress lobes, tunnel door + frame, sign boards.
- Tertiary: spots, lanterns, chains, sign icon / hourglass / dashes / bolts, leaf clumps, rocks, pebbles, tiny mushrooms.

## 4. Signature features
1. Huge red low-poly cap, tilted (left lower), with large raised cream spots, full 9.5 m width.
2. Fan of thick cream gill ribs hanging under the cap, converging on the trunk.
3. Two side mushrooms growing from the trunk: right one bigger and higher, left one smaller and lower.
4. Arched tunnel at the base with the two-part sign above it and two lanterns hanging at its sides.

## 5. Surface style per component
- Main cap, side caps, tiny mushroom caps: **round low-poly** (soft outline, medium flat planes visible, no hard creases): main cap 24 segments, sharp at 20 deg, rim roll kept soft; side caps 16 segments, sharp at 30 deg; tiny caps 9 segments, 20 deg.
- Spots: **smooth** raised pads.
- Gills: **smooth** rounded ribs.
- Trunk, side stems, door rings: **smooth** (gradient shading, soft grooves); only the carved tunnel edges stay crisp (80 deg).
- Sign boards, bolts, lanterns: **hard faceted** (cut wood, metal) -> sharp at ~35 deg.
- Rocks / pebbles: **smooth** rounded stones (changed from round low-poly after critic round 10: faceted rocks read as crumbs).
- Leaves: **smooth** - a low mound plus closed, thick, cupped leaves, one object per clump.
