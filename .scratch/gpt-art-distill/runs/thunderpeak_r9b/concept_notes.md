# Thunderpeak concept notes

Concept 1536x1024 px. Asset bbox (rock + clouds, no shadow): x 222..1305, y 35..905 (ground line y≈905).
Model mapping: 1 px = 0.01 m, x_m = (px - 763)/100, z_m = (905 - py)/100. Width 10.83 m, height 8.70 m.

## 1. Components
- Primary: main peak (right of centre), left peak (lower, behind-left).
- Secondary: ~25 big flat-topped rock blocks stepping down the flanks; tunnel portal mass; 3 clouds (summit cloud, left-peak cloud, small right cloud).
- Tertiary: lightning bolt (emissive), glowing tunnel frame strips, wooden sign (2 boards, trims, rivets, mushroom icon, hourglass, dashes), 2 hanging lanterns, 7 grass tufts, small boulders at the tunnel foot.

## 2. Proportion sheet (px -> fractions of W=1083, H=870)
- Overall W:H = 1.245.
- Main peak rock apex (905,150): x 0.63 W, top 0.87 H (cloud top 1.00 H at x≈0.62 W).
- Left peak rock apex (570,270): x 0.32 W, top 0.73 H (its cloud top 0.81 H).
- Valley between peaks (690,345): x 0.43 W, 0.64 H.
- Base: left edge x 0.00 at 0.03 H, right edge x 1.00 at 0.03 H. Width at 0.5 H: 0.18..0.85 W (rock blocks); at 0.7 H only peaks.
- Right flank: (1135,450) 0.52 H at x 0.84 W; (1260,650) 0.29 H at x 0.96 W.
- Left flank: left ledge top (350..520, 450) 0.52 H at x 0.12..0.27 W; left column top (222..330, 640) 0.30 H.
- Clouds: summit 685..1112 x 35..215 (0.39 W x 0.21 H, W:H 2.4); left 400..688 x 195..340 (0.27 W x 0.17 H); right 965..1145 x 265..340 (0.17 W x 0.09 H).
- Tunnel opening (dark): x 700..860 at floor, widest ≈ 680..880 at y 730, arch top y 650: width 0.15..0.18 W, height 0.29 H, centre x 0.52 W. Slanted/hexagonal arch, deep and dark.
- Glow frame strips: "<" left jamb (680,655)->(585,725)->(640,895); ">" right jamb (870,655)->(945,730)->(885,895); band ≈ 30 px.
- Bolt centreline: (925,160) -> (800,278) -> (962,262) -> (652,450) -> (765,458) -> (920,530) -> behind sign. Band ≈ 45 px. 2 zigzags (3 diagonals, 2 jogs). Runs summit -> sign -> splits into the two tunnel jambs.
- Sign: upper board 650..870 x 490..570 (peaked roof to 485), lower board 635..880 x 570..640; i.e. 0.20 W x 0.09 H and 0.23 W x 0.08 H, centred x 0.50 W, bottom at 0.30 H.
- Lanterns: x 685 and 830, y 665..745 (0.09 H tall), hung from the lower board.
- Grass tufts at (415,450) (635,385) (420,630) (1040,545) (1160,730) (505,895) (960,905).

## 3. Hierarchy
- Primary: main peak, left peak.
- Secondary: rock blocks (left ledge, left column, front-left blocks, right shoulder, right upper ledge, right column, lower-right blocks, tunnel-foot boulders), tunnel portal + opening, clouds.
- Tertiary: bolt, frame strips, sign parts, lanterns, grass.

## 4. Signature features
1. Lightning bolt from under the summit cloud down to the sign, full length, 2 zigzags.
2. Slanted tunnel opening with "<" ">" glowing jambs, deep dark interior.
3. Wooden sign with mushroom icon over the tunnel, two lanterns hanging below.
4. Two cloud-capped peaks, the main one clearly taller, right of centre.

## 5. Surface style
- Rock (peaks, blocks, boulders): hard faceted — big flat planes, chamfered flat-topped blocks. Sharp 35°.
- Clouds: round low-poly — soft round outline, visible medium planes. Sharp ≈20°.
- Bolt / frame strips: hard faceted raised strips.
- Sign wood, lanterns: hard faceted man-made (chamfered boards).
- Grass: round low-poly curved blades.
