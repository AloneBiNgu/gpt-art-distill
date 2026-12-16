# Mushroom house — concept notes

Concept: `concepts/mushroom.png`, 1369 x 1149 px. Foreground bbox (bg distance > 0.06): x 42-1327, y 20-1096.
World mapping used in the build: 1 px = 0.01 m, `x = (px - 684.5) / 100`, `z = (1096 - py) / 100`.
Overall: 12.85 m wide x 10.76 m tall, **W:H = 1.19**.

## 1. Components (each its own object)
| Component | Objects |
|---|---|
| Main cap (red, cream spots) | `cap_01`, `gills_01`, `spot_*` |
| Trunk (house body, flared roots) | `trunk_01` (tunnel cut in) |
| Tunnel frame (flared arch rim) | `tunnelframe_01` |
| Right side mushroom | `cap_02`, `gills_02`, `stem_01`, spot |
| Left side mushroom | `cap_03`, `gills_03`, `stem_02`, spot |
| Sign: upper arched board + mushroom icon | `signboard_01`, `signframe_02`, `signicon_01` |
| Sign: lower board + frame + hourglass/dashes | `signboard_02`, `signframe_01`, `signicon_02` |
| Lanterns (2, hang from lower sign) | `lantern_01..02` |
| Ground toadstools (3) | `toadstool_01..03` + spots |
| Leaf bushes (4) | `bush_01..04` |
| Rocks (3 + 2 pebbles) | `rock_01..05` |

## 2. Proportion sheet (measured, px → fraction of W / H)
- Main cap: apex (755, 20) → 1.00 H, x at 0.55 W (apex right of centre). Widest: left tip px 44 at y≈460 (0.59 H), right tip px 1327 at y≈340 (0.70 H) → cap is tilted, left side lower by ~1.1 m. Cap spans the full width (1.00 W).
- Main cap rim bottom: left ≈ y 545 (0.51 H), right ≈ y 475 (0.58 H). Rim band ≈ 85 px thick (0.08 H).
- Gills: visible from rim lip down to the trunk top at y≈520 (0.54 H).
- Trunk: top (y 520-600) px 455-860 → r ≈ 2.0 m; y 740 r ≈ 2.45; y 860 r ≈ 3.5; base (y 1000-1090) px 240-1120 → r ≈ 4.4 incl. root flare. Centre x ≈ -0.05 (base) to -0.27 (top).
- Right mushroom cap: px 840-1265 (0.62-0.95 W), top y 445 (0.61 H), rim bottom ≈ y 640 (0.42 H); R 2.1 m. Stem from trunk (920, 820) to (1010, 640), r ≈ 0.5.
- Left mushroom cap: px 153-440 (0.09-0.31 W), top y 570 (0.49 H), rim bottom ≈ y 715 (0.35 H); R 1.44 m. Stem from trunk (420, 830) to (330, 700), r ≈ 0.4.
- Main-cap spots: big px 600-999 x y 20-226 (0.31 W x 0.19 H, centre 0.59 W / 0.90 H); left px 220-394 x y 190-335 (centre 0.21 W / 0.78 H). Right-mushroom spot px 1098-1209, y 460-530. Left-mushroom spot px 200-284, y 565-619.
- Tunnel: inner dark arch px 575-760 (0.15 W wide), top y 880 (0.20 H) → 1.85 m x 2.16 m. Outer flared frame px 485-850 (0.28 W), top y 810 (0.27 H).
- Lower sign: px 510-817 x y 703-812 (0.24 W x 0.10 H). Upper arched sign: px 530-797 x y 597-705, top arched. Mushroom icon px 630-690, y 625-695. Hourglass px 560-600, y 733-783; 4 dashes px 615-755 at y 760.
- Lanterns: hang from the lower sign bottom (y 812) at px 555 and 778; body y 840-915 (0.75 m tall).
- Bushes: left-upper px 176-310 y 830-960; left-low px 255-380 y 940-1090; right-upper px 1025-1145 y 820-960; right-low px 860-1090 y 950-1090.
- Toadstools: px 338-440 top y 982; px 300-365 top y 1028; px 942-1013 top y 1008. Rocks: px 230-300 (h 0.95 m), px 410-465 (h 0.45), px 868-960 (h 0.7).

## 3. Hierarchy
- Primary: main cap; trunk.
- Secondary: gills ring; two side mushrooms; tunnel opening + frame; root flares.
- Tertiary: cap spots, sign boards and icons, lanterns, bushes, toadstools, rocks.

## 4. Signature features
1. Huge red cap with big raised cream spots (one very large spot near the apex, one on the left).
2. Radial cream gills under every cap, converging on the stem.
3. Arched tunnel at the trunk base with a flared frame, deep dark interior, two lanterns either side.
4. Two smaller mushrooms branching off the trunk left (low, small) and right (higher, larger).
5. Two-tier wooden sign above the tunnel (arched top board with mushroom icon; lower board with hourglass + dashes).

## 5. Surface style
- **Soft:** caps (curved outline, rolled rims; the concept shows gentle low-poly planes on the caps but no hard creases, so built soft with a moderate segment count), gills, trunk, side stems, spots, toadstools, leaves, tunnel frame.
- **Faceted:** rocks, sign wood boards/frames, lantern metal.
