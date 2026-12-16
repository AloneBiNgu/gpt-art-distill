# mushroom — concept notes

Concept 1369×1149 px; foreground bbox x 42..1327, y 18..1099 → W 1285 px, H 1081 px, **W:H = 1.19**.
Scale: H = 10 m → s = 10/1081 m/px. World X = (px − 670)·s (trunk axis at px 670), Z = (1099 − py)·s.

## 1. Components
| component | object(s) | notes |
|---|---|---|
| big cap (primary) | `mushroom_cap_01` | wide dome, rolled rim, peak right of centre |
| big-cap gills (secondary) | `mushroom_gills_01` | ~28 rounded radial ribs on a concave underside |
| trunk (primary) | `mushroom_trunk_01` | flared fluted cone, root lobes at the base, tunnel cut in front |
| side mushroom L/R (secondary) | `mushroom_cap_02/03`, `mushroom_gills_02/03`, `mushroom_stem_02/03` | grow out of the trunk flanks |
| spots (tertiary) | `mushroom_spot_01..` | raised cream pads |
| sign (tertiary) | `mushroom_signboard_01/02`, `mushroom_signicon_01/02` | upper arched board + mushroom icon, lower framed board + hourglass + dashes |
| lanterns (tertiary) | `mushroom_lantern_01/02` | hang from lower board, either side of the arch |
| tiny mushrooms (tertiary) | `mushroom_minicap_01..03` (+ stems, dots) | at base, 2 left 1 right |
| rocks (tertiary) | `mushroom_rock_01..05` | rounded pebbles at the base |
| leaf bushes (tertiary) | `mushroom_bush_01..04` | 2 per side: one on the flank, one at the base front |

## 2. Proportion sheet (px → fraction of W/H → metres)
- Overall W:H 1.19 → 11.9 m × 10 m.
- Big cap: x 42..1327 (full width, 0..1 W); peak y 18 at x 766 (0.56 W, **right of trunk axis by +0.9 m**); rim extremes left (45, 450) Z 6.0, right (1327, 340) Z 7.0 → rim rolls ~5° down to the left. Dome rise above rim ≈ 3.1–3.4 m (0.33 H). Rim band ≈ 60–90 px (0.6–0.8 m) thick.
- Gills visible y 320..545; they meet the trunk at y ≈ 520 (Z 5.35); front rim lower edge at centre y ≈ 375 (Z 6.7) → underside rises ~1.3 m from stem to rim (concave umbrella).
- Trunk half-width: Z 0 → 4.37 m (x 200..1146), Z 1 → 4.2, Z 2 → 3.4, Z 3 → 2.6, Z 4 → 2.2, Z 5 → 1.85, Z 5.4 → 1.7. Narrowest just under the gills.
- Tunnel: outer arch x 483..850 (0.29 W, 3.4 m), top y 812 (Z 2.65, 0.25 H); inner dark arch x 560..790 (2.1 m), top y 860 (Z 2.2). Floor y ≈ 1085.
- Sign upper board: x 530..797, y 597..705 (X −1.30..1.17, Z 3.64..4.64), arched top. Lower board: x 510..818, y 702..812 (X −1.48..1.37, Z 2.65..3.66). Hourglass x 557..600; dashes x 612..755 at y 758.
- Lanterns: x 527..582 and 748..805 (X −1.07, +0.98), body y 838..912 (Z 2.41..1.73), hang from y 815 (Z 2.63).
- Side cap L: x 152..440 (X −3.46 centre, Ø 2.66 m), top y 570 (Z 4.89), rim y ≈ 690–733; tilts down-left ~6°; spot (260, 602) Ø ~0.8 m. Stem enters trunk at x 300..420, y 760..830.
- Side cap R: x 838..1265 (X 3.52 centre, Ø 3.95 m), top y 445 (Z 6.05), rim y ≈ 610–695; tilts down-right ~4°; spot (1143, 511) Ø ~1.0 m. Stem Ø ~1.3 m, enters trunk at x 900..1030, y ≈ 820.
- Big-cap spots: big (625..975, 30..250) centre X 1.21, Z 8.87, Ø ≈ 3.2 m; left (237..410, 203..357) centre X −3.2, Z 7.57, Ø ≈ 1.6 m.
- Base: tiny mushrooms at x 338..440 (cap Z 0.6..1.1), 300..365 (Z ≤ 0.68), 940..1015 (Z ≤ 0.87); rocks x 210..290 (h 0.97), 410..465, 870..950; bushes x 178..305 / y 830..960, 255..375 / 945..1090, 1025..1146 / 820..960, 860..1095 / 950..1090.

## 3. Hierarchy
- Primary: big cap, trunk.
- Secondary: gills, side mushrooms (cap + stem + gills), tunnel opening, root lobes/flutes.
- Tertiary: spots, sign + glyphs, lanterns, tiny mushrooms, rocks, bushes.

## 4. Signature features
1. Huge red cap with big cream spots (one very large spot on the crown, one on the left slope), peak right of centre.
2. Cream radial gills under the cap, visible from the front (concave underside).
3. Flared fluted trunk with a deep, round-arched tunnel whose frame steps inward in rings.
4. Two smaller red mushrooms growing out of the trunk flanks (left lower/smaller, right higher/bigger).
5. Two-tier wooden sign above the tunnel with two hanging lanterns.

## 5. Surface style
- Caps (all): **round low-poly** — round outline, clearly visible medium planes, no hard creases. 18–22 segments, sharp by angle 20°.
- Spots: smooth raised pads.
- Gills: smooth rounded ribs.
- Trunk, stems: **smooth** with soft vertical flutes (gradient shading, no planes).
- Sign, lanterns: hard faceted (cut wood/metal), sharp 35°.
- Rocks: round low-poly. Leaves: smooth.
